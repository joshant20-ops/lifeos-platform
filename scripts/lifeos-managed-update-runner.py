#!/usr/bin/python3 -I
"""Original managed Predbat lifecycle; native HA discovery, Restic, single native request."""
import argparse
import contextlib
from datetime import datetime
import fcntl
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time
import types
import zipimport

INSTALL = Path("/usr/local/libexec/lifeos-managed-update")
ROOT = Path("/mnt/docker-data/predbat/config")
STATE = Path("/var/lib/homelab-ha-update")
LAUNCHER = Path("/usr/local/sbin/ha-update")
LAUNCHER_SHA = "1cd1d51fc1e5717879a7a0d5273d3c26c740478f3c1dda35aaa21700fde694f4"
# Coordinated Core updater upgrade: accept only the two exact reviewed archives.
LAUNCHER_SHAS = frozenset((LAUNCHER_SHA,
    "0557ca726fcdcf5c5d0bf461ca0231230d360926f164dd3c7878eb6e5925d7b3"))
REPO = "/mnt/synology-backups/restic/lifeos-pi5"
PASSWORD_FILE = "/etc/lifeos/restic-password"
JOURNAL = STATE / "managed-predbat-attempt.json"
VERSION = re.compile(r"v[0-9]+\.[0-9]+\.[0-9]+")
HEX = re.compile(r"[0-9a-f]{40}")
PREVIOUS = STATE / "predbat-v10.1.0-attempt.json"
SANITY = Path("/opt/stacks/lifeos-energy/predbat-sanity-export/latest.json")
MAX_BYTES = 8 * 1024 * 1024

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def blob(data):
    return hashlib.sha1(b"blob %d\0" % len(data)+data).hexdigest()

def read_regular(path):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        st=os.fstat(f.fileno())
        require(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_size<=MAX_BYTES,
                "Unsafe local file")
        raw=f.read(MAX_BYTES+1)
        require(len(raw)==st.st_size,"Changed local file")
        return raw,st

def absent(path):
    try: path.lstat()
    except FileNotFoundError: return True
    return False

def root_file(path,mode=None):
    st=path.lstat()
    require(path.resolve()==path and stat.S_ISREG(st.st_mode) and st.st_uid==0 and st.st_nlink==1
            and not st.st_mode&0o022 and (mode is None or stat.S_IMODE(st.st_mode)==mode),
            "Unsafe installed file")

def host_context():
    root_file(LAUNCHER)
    root_file(STATE/"controls.json",0o600)
    require(digest(read_regular(LAUNCHER)[0]) in LAUNCHER_SHAS,"Review changed HA launcher first")
    sys.path.insert(0,str(LAUNCHER))
    module=types.ModuleType("reviewed_ha_host")
    exec(zipimport.zipimporter(str(LAUNCHER)).get_code("__main__"),module.__dict__)
    token=module.saved_token()
    require(token is not None,"Save validated HA credential locally first")
    probe=module.Host(token,{},())
    probe.identity()
    controls=module.saved_controls(module.registry_rows(probe.config),None)
    require(controls is not None,"Verified local controls absent")
    host=module.Host(token,dict(predbat="predbat.status",**controls),("Demand",))
    host.identity()
    return host,token

def docker_identity():
    raw=subprocess.check_output(["/usr/bin/docker","--host","unix:///var/run/docker.sock",
        "container","inspect","predbat"],stdin=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
        timeout=15,env={"PATH":"/usr/bin:/bin"})
    row,=json.loads(raw)
    labels=row["Config"]["Labels"]
    require(row["Name"]=="/predbat" and row["State"]["Running"] is True
            and re.fullmatch(r"sha256:[a-f0-9]{64}",row["Image"])
            and row["Config"]["Image"]=="nipar44/predbat_addon@"+row["Image"]
            and labels["com.docker.compose.project"]=="predbat"
            and labels["com.docker.compose.service"]=="predbat"
            and labels["com.docker.compose.project.config_files"]=="/opt/stacks/predbat/docker-compose.yml",
            "Unexpected Predbat container")
    mount,=[m for m in row["Mounts"] if m["Destination"]=="/config"]
    require(mount["Type"]=="bind" and mount["Source"]==str(ROOT) and ROOT.resolve()==ROOT
            and mount["RW"] is True and not any(m["Destination"].startswith("/config/") for m in row["Mounts"]),
            "Unexpected Predbat data mount")
    require((row["State"].get("Health") or {}).get("Status") in (None,"healthy"),"Predbat unhealthy")
    return row["Id"],row["State"]["StartedAt"]

def versions(host):
    row=host._get("/api/states/update.predbat_version")
    a=row["attributes"]
    old,new=a["installed_version"],a["latest_version"]
    require(row["entity_id"]=="update.predbat_version" and all(isinstance(x,str) and VERSION.fullmatch(x)
            for x in (old,new)) and a.get("in_progress",False) in (False,0),"Unverified native version")
    if old==new and row["state"]=="off": return old,new,None
    require(row["state"]=="on" and tuple(map(int,new[1:].split(".")))>tuple(map(int,old[1:].split("."))),
            "Unexpected native version state")
    auto=host._get("/api/states/switch.predbat_auto_update")
    require(auto["entity_id"]=="switch.predbat_auto_update" and auto["state"]=="off","Native auto update active")
    select=host._get("/api/states/select.predbat_update")
    require(select["entity_id"]=="select.predbat_update","Unexpected native selector")
    choices=[x for x in select["attributes"]["options"] if isinstance(x,str) and len(x)<=512
             and x.split(" ",1)[0]==new and " (beta)" not in x]
    require(len(choices)==1,"Exact native version option unavailable")
    return old,new,choices[0]

def github(path):
    conn=http.client.HTTPSConnection("api.github.com",timeout=20)
    try:
        conn.request("GET","/repos/springfall2008/batpred/"+path,
                     headers={"User-Agent":"lifeos-managed-update","Accept":"application/vnd.github+json"})
        r=conn.getresponse()
        require(r.status==200,"Upstream release evidence unavailable")
        raw=r.read(4*1024*1024+1)
        require(len(raw)<=4*1024*1024,"Upstream evidence too large")
        return json.loads(raw)
    finally: conn.close()

def tag(version):
    require(VERSION.fullmatch(version),"Nonstable release")
    obj=github("git/ref/tags/"+version)["object"]
    require(obj["type"]=="commit" and HEX.fullmatch(obj["sha"]),"Unverified release commit")
    return obj["sha"]

def release(version,notes=False):
    commit=tag(version)
    body=""
    if notes:
        r=github("releases/tags/"+version)
        require(r["tag_name"]==version and r["draft"] is False and r["prerelease"] is False
                and isinstance(r["body"],str) and r["body"].strip(),"Stable release notes unavailable")
        body=r["body"]
    tree=github("git/trees/"+commit+"?recursive=1")
    require(tree.get("truncated") is False,"Incomplete upstream tree")
    files={}
    for f in tree["tree"]:
        if not re.fullmatch(r"apps/predbat/[^/]+",f["path"]) or f["type"]=="tree":
            continue
        require(re.fullmatch(r"apps/predbat/[A-Za-z0-9][A-Za-z0-9._-]*",f["path"])
                and f["type"]=="blob" and f["mode"] in ("100644","100755") and HEX.fullmatch(f["sha"]),
                "Unexpected upstream file")
        name=f["path"].split("/")[-1]
        require(name not in files and name not in ("apps.yaml","secrets.yaml","manifest.yaml"),"Unsafe upstream file")
        files[name]=f["sha"]
    require({"predbat.py","enphase.py","download.py"}<=files.keys() and 50<=len(files)<=500,
            "Incomplete application tree")
    return {"version":version,"commit":commit,"files":files,"release_notes":body}

def baseline(root,old,new,policy):
    require(absent(root/"git_version.txt"),"Development marker present")
    patches=policy.get("reviewed_local_patches",{}).get(old["version"],{})
    if patches:
        reviewed=policy.get("reviewed_transitions",{}).get(old["version"]+":"+new["version"],{})
        require(reviewed.get("commit")==new["commit"] and reviewed.get("enphase_blob")==new["files"]["enphase.py"],
                "Locally patched predecessor needs reviewed upstream replacement")
    for name,sha in old["files"].items():
        raw,_=read_regular(root/name)
        require(blob(raw)==sha or digest(raw)==patches.get(name),"Unknown live application change: "+name)
    # New release must not replace unrelated local files. Removed files need review.
    require(old["files"].keys()<=new["files"].keys(),"Upstream removed files; manual reconciliation required")
    for name in new["files"].keys()-old["files"].keys():
        require(absent(root/name),"New release file collision: "+name)
    return config_hashes(root,old)

def config_hashes(root,old):
    names=["apps.yaml","manifest.yaml"]+[n for n in ("secrets.yaml",) if not absent(root/n)]
    return {n:digest(read_regular(root/n)[0]) for n in names}

def check_target(root,new):
    for name,sha in new["files"].items():
        require(blob(read_regular(root/name)[0])==sha,"Target code differs: "+name)

def gate(host):
    require(host.healthy(),"Home Assistant unhealthy")
    return host.predbat_ready() and host.predbat_status()=="Demand"

def wait_gate(host,revalidate=lambda:None,seconds=900,after=None):
    deadline=time.monotonic()+seconds
    while True:
        if gate(host) and (after is None or all(t>after for t in host._pack_reports.values())):
            revalidate()
            if gate(host) and time.monotonic()<=deadline:
                return
        require(time.monotonic()<deadline,"Natural battery agreement/advancement not established")
        print("Waiting for fresh agreeing reports; no forced poll.",flush=True)
        time.sleep(min(60,max(0,deadline-time.monotonic())))

def restic(*args,timeout=900):
    # A lock conflict is a normal HOLD, never unlock or forget from an update.
    env={"PATH":"/usr/bin:/bin","HOME":"/root","RESTIC_REPOSITORY":REPO,"RESTIC_PASSWORD_FILE":PASSWORD_FILE}
    result=subprocess.run(["/usr/bin/restic","--retry-lock","5m",*args],env=env,
        stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout)
    require(result.returncode==0,"Restic lock contention (no update)" if result.returncode==11
            else "Restic command failed (no update)")
    return result.stdout

def backup(root,old,config):
    require(subprocess.run(["/usr/bin/mountpoint","-q","/mnt/synology-backups"],
        stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0,
        "Backup NAS not mounted")
    # Bound restore staging space so it cannot exhaust the Pi root filesystem.
    total=0
    for folder,dirs,files in os.walk(root,followlinks=False):
        for name in dirs+files:
            path=Path(folder)/name
            st=path.lstat()
            require(stat.S_ISDIR(st.st_mode) or stat.S_ISREG(st.st_mode),"Unsupported linked/special data path")
            if stat.S_ISREG(st.st_mode): total+=st.st_size
    require(shutil.disk_usage(STATE).free>=2*1024**3+2*total,"Insufficient space for isolated Restic restore")
    # Dedicated snapshot of the actual bind mount. No retention operation here.
    out=restic("backup","--json","--tag","lifeos-pi5","--tag","lifeos-predbat-update",str(root))
    rows=[json.loads(line) for line in out.splitlines() if line]
    summaries=[r for r in rows if r.get("message_type")=="summary"]
    require(len(summaries)==1,"Missing snapshot receipt")
    require(shutil.disk_usage(STATE).free>=2*1024**3+2*max(total,summaries[0].get("total_bytes_processed",total)),
            "Insufficient space for isolated Restic restore")
    short=summaries[0]["snapshot_id"]
    require(re.fullmatch(r"[0-9a-f]{8,64}",short),"Invalid snapshot ID")
    snap,=json.loads(restic("snapshots","--json",short))
    sid=snap["id"]
    require(re.fullmatch(r"[0-9a-f]{64}",sid) and sid.startswith(short)
            and snap["paths"]==[str(root)] and "lifeos-predbat-update" in snap["tags"],"Wrong snapshot scope")
    with tempfile.TemporaryDirectory(prefix="predbat-restic-verify-",dir=STATE) as temp:
        restic("restore",sid,"--target",temp,"--verify")
        restored=Path(temp)/str(root).lstrip("/")
        require(restored.resolve()==restored and restored.is_dir(),"Restore scope missing")
        # Compare every old application byte to the actual live file, plus config.
        for name in old["files"]:
            require(read_regular(restored/name)[0]==read_regular(root/name)[0],"Restore application differs: "+name)
        require(config_hashes(restored,old)==config and config_hashes(root,old)==config,"Configuration changed during backup")
        # Check actual SQLite files, never open a live database or restore over production.
        for p in restored.rglob("*"):
            if p.is_symlink() or not p.is_file(): continue
            with p.open("rb") as f: header=f.read(16)
            if header==b"SQLite format 3\0":
                with contextlib.closing(sqlite3.connect(p.as_uri()+"?mode=ro",uri=True,timeout=5)) as db:
                    require(db.execute("PRAGMA quick_check").fetchall()==[("ok",)],"Restored SQLite check failed")
    print("Restic exact Predbat snapshot and isolated restore verified:",sid,flush=True)
    return sid

def sanity_pass(after=0):
    try:
        raw,st=read_regular(SANITY)
        row=json.loads(raw)
        when=datetime.fromisoformat(row["generated_at"]).timestamp()
        a=row["sanity_assessment"]
        return (0<=time.time()-when<=900 and when>after and st.st_mtime>=when-2
                and a["level"]=="PASS" and a["fail_flags"]==[]
                and a["requires_operator_attention"] is False)
    except (OSError,ValueError,KeyError,TypeError,AttributeError):
        return False

def wait_sanity(after,seconds=900):
    deadline=time.monotonic()+seconds
    while not sanity_pass(after):
        require(time.monotonic()<deadline,"Fresh specialist sanity PASS unavailable; preserve journal")
        print("Waiting for normal Predbat sanity report; no forced poll.",flush=True)
        time.sleep(min(60,max(0,deadline-time.monotonic())))

def finish(attempt):
    # Retain the receipt before allowing any later independent update.
    dest=STATE/("managed-predbat-accepted-"+attempt["version"]+"-"+attempt["commit"]+".json")
    require(absent(dest),"Accepted journal already exists; reconcile")
    os.link(JOURNAL,dest,follow_symlinks=False)
    JOURNAL.unlink()
    fd=os.open(STATE,os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    print("MANAGED_UPDATE_ACCEPTED="+attempt["version"])

def accept_local(attempt):
    target=attempt["version"]
    require(sys.stdin.isatty() and input("Review actual plan/export and recovery evidence. Type ACCEPT AND ENABLE PREDBAT "+target+": ")==
            "ACCEPT AND ENABLE PREDBAT "+target,"Acceptance pending")
    finish(attempt)
    marker=INSTALL/"automatic-enabled"
    if absent(marker):
        with marker.open("x") as f:
            f.write("approved\n")
            f.flush();os.fsync(f.fileno())
        fd=os.open(INSTALL,os.O_DIRECTORY)
        try: os.fsync(fd)
        finally: os.close(fd)
    root_file(marker,0o600)
    print("MANAGED_UPDATE_AUTO=ENABLED")

def native_request(token,option):
    conn=http.client.HTTPConnection("127.0.0.1",8123,timeout=20)
    try:
        conn.request("POST","/api/services/select/select_option",
           body=json.dumps({"entity_id":"select.predbat_update","option":option}),
           headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
        require(conn.getresponse().status==200,"Native request unconfirmed; never replay")
    finally: conn.close()

def persist_attempt(record):
    with JOURNAL.open("x") as f:
        json.dump(record,f)
        f.flush();os.fsync(f.fileno())
    fd=os.open(STATE,os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)

def disposition(policy,old,new):
    # Reuse original risk classification, but never the fabricated PASS observation.
    import managed_updates as mu
    risk,_=mu.classify_risk("predbat",old["version"],new,policy["risk_terms"])
    a,b=(tuple(map(int,r["version"][1:].split("."))) for r in (old,new))
    return ("routine" if risk=="routine" and a[:2]==b[:2] and b[2]==a[2]+1
            and old["files"]["enphase.py"]==new["files"]["enphase.py"]
            and old["files"].keys()==new["files"].keys() and not policy.get("reviewed_local_patches",{}).get(old["version"])
            else "review")

def run(mode,policy):
    host,token=host_context()
    require(absent(PREVIOUS),"Historical release-specific attempt exists; reconcile before use")
    if not absent(JOURNAL):
        root_file(JOURNAL,0o600)
        require(mode in ("verify","accept"),"Unresolved native update journal; use verify, never replay")
        attempt=json.loads(read_regular(JOURNAL)[0])
        require(VERSION.fullmatch(attempt["version"]) and HEX.fullmatch(attempt["commit"])
                and re.fullmatch(r"[0-9a-f]{64}",attempt["snapshot"])
                and attempt["request"]=="may_have_been_sent","Malformed attempt journal")
        # Keep the journal after a request until explicit verified acceptance.
        require(tuple(attempt["container"])==docker_identity(),"Container changed since request")
        new=release(attempt["version"])
        require(new["commit"]==attempt["commit"],"Target release moved")
        row=host._get("/api/states/update.predbat_version")
        require(row["attributes"]["installed_version"]==new["version"]
                and row["attributes"].get("in_progress",False) in (False,0),"Target native version not confirmed")
        check_target(ROOT,new)
        observed=time.time()
        wait_gate(host,after=max(observed,attempt["sent_at"]))
        wait_sanity(observed)
        print("MANAGED_UPDATE_POSTCHECK=PASS; snapshot retained.")
        if mode=="accept": accept_local(attempt)
        return
    require(mode not in ("verify","accept"),"No managed attempt to verify")
    current=versions(host)
    print("Predbat native installed="+current[0]+" latest="+current[1],flush=True)
    if current[2] is None:
        print("MANAGED_UPDATE_DECISION=CURRENT"); return
    if mode=="observe" or (mode=="auto" and absent(INSTALL/"automatic-enabled")):
        print("MANAGED_UPDATE_DECISION=AVAILABLE (observation only; automatic apply not enabled)"); return
    cid=docker_identity()
    old,new=release(current[0]),release(current[1],notes=True)
    config=baseline(ROOT,old,new,policy)
    risk=disposition(policy,old,new)
    print("MANAGED_UPDATE_RISK="+risk+" target="+new["version"]+" commit="+new["commit"],flush=True)
    if mode=="auto":
        # No auto apply until local first full recovery and runtime acceptance.
        require(policy.get("auto_update") is True and risk=="routine","Release requires explicit review")
        root_file(INSTALL/"automatic-enabled",0o600)
    if mode=="apply":
        require(sys.stdin.isatty(),"Explicit local maintenance approval required")
        require(input("Confirm separate recoverable app data backup, export plan review, maintenance window and no concurrent updater. Type UPDATE PREDBAT "+new["version"]+": ")==
                "UPDATE PREDBAT "+new["version"],"Cancelled")
    wait_gate(host)
    wait_sanity(0)
    sid=backup(ROOT,old,config)
    def revalidate():
        require(docker_identity()==cid and versions(host)==current and tag(new["version"])==new["commit"]
                and tag(old["version"])==old["commit"],"Target or container changed")
        require(baseline(ROOT,old,new,policy)==config,"Live config changed since backup")
        require(sanity_pass(),"Specialist sanity report changed or stale")
    wait_gate(host,revalidate)
    if mode=="prepare":
        print("MANAGED_UPDATE_PREPARE=PASS; no request sent");return
    require(mode in ("apply","auto"),"Unknown mode")
    attempt={"version":new["version"],"commit":new["commit"],"container":list(cid),
             "snapshot":sid,"sent_at":time.time(),"request":"may_have_been_sent"}
    persist_attempt(attempt)
    native_request(token,current[2])
    print("Native request acknowledged; verify exact application and fresh pack samples. Never replay.")
    end=time.monotonic()+300
    while time.monotonic()<end:
        row=host._get("/api/states/update.predbat_version")
        if row["attributes"]["installed_version"]==new["version"]:
            require(docker_identity()==cid,"Container changed")
            check_target(ROOT,new)
            post,_=host_context()
            observed_at=time.time()
            wait_gate(post,after=observed_at)
            wait_sanity(observed_at)
            print("MANAGED_UPDATE_POSTCHECK=PASS; exact app, natural battery samples, specialist sanity.")
            if mode=="auto": finish(attempt)
            else: accept_local(attempt)
            return
        time.sleep(15)
    raise ValueError("Native update outcome unconfirmed; use verify, never replay")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--target",required=True,choices=("predbat",))
    p.add_argument("--mode",default="observe",choices=("observe","prepare","apply","auto","verify","accept"))
    a=p.parse_args()
    require(os.geteuid()==0 and Path(__file__).resolve()==INSTALL/"lifeos-managed-update-runner.py",
            "Only the fixed root-owned local installation may execute this lifecycle")
    require(INSTALL.resolve()==INSTALL and INSTALL.stat().st_uid==0 and not INSTALL.stat().st_mode&0o022
            and STATE.resolve()==STATE and STATE.stat().st_uid==0 and stat.S_IMODE(STATE.stat().st_mode)==0o700,
            "Unsafe installation or local state")
    for f in ("lifeos-managed-update-runner.py","managed_updates.py","managed_updates.json"):
        root_file(INSTALL/f)
    sys.path.insert(0,str(INSTALL))
    import managed_updates as mu
    policy=mu.load_policy(INSTALL/"managed_updates.json")["targets"]["predbat"]
    os.umask(0o077)
    # Existing Core transaction lock and legacy local Predbat lock; no concurrent maintenance.
    with contextlib.ExitStack() as stack:
        for path in (STATE/"journal",STATE/"predbat-native.lock"):
            fd=os.open(path,os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
            stack.callback(os.close,fd)
            st=os.fstat(fd)
            require(stat.S_ISREG(st.st_mode) and st.st_uid==0 and st.st_nlink==1 and not st.st_mode&0o077,
                    "Unsafe maintenance lock")
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        # Check the existing transaction ledger while holding its exclusive lock.
        core=STATE/"journal"
        with contextlib.closing(sqlite3.connect(core.as_uri()+"?mode=ro",uri=True)) as db:
            names={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            require("attempts" not in names or not db.execute("SELECT 1 FROM attempts WHERE phase IN ('applying','restoring','manual','watch')").fetchone(),
                    "Core maintenance reconciliation pending")
        run(a.mode,policy)

if __name__=="__main__":
    try: main()
    except (Exception,KeyboardInterrupt) as e:
        print("MANAGED_UPDATE_HOLD:",str(e) if type(e) is ValueError else type(e).__name__,file=sys.stderr)
        sys.exit(1)
