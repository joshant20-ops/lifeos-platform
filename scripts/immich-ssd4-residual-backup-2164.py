#!/usr/bin/env python3
"""Bounded independent backup of SSD4 residual files, encrypted on the shared NTFS HDD."""
import os,sys,stat,subprocess,hashlib,json,time,shutil,fcntl,tempfile
from pathlib import Path
BASE=Path('/mnt/ssd4-verified/Tailor_1')
W=Path.home()/'.local/state/ssd4-recovery'
DEST=Path('/mnt/immich-backup/SSD4-Residual-20261231')
KEY=W/'residual-archive.key'
GIB=2**30
RESERVE=30*GIB
CAP=175*GIB

def atomic(p,data):
    t=p.with_suffix(p.suffix+'.tmp')
    with open(t,'w') as f:
        json.dump(data,f);f.flush();os.fsync(f.fileno())
    os.replace(t,p)

def guard():
    for n in ('sdb','sdb1'):
        if Path('/sys/class/block/'+n+'/ro').read_text().strip()!='1':raise RuntimeError('physical protection lost')
    mount=subprocess.check_output(['findmnt','-n','-o','SOURCE,OPTIONS','--mountpoint','/mnt/ssd4-verified'],text=True).strip().split()
    if len(mount)!=2 or mount[0]!='/dev/nbd0' or 'ro' not in mount[1].split(','):raise RuntimeError('source not read-only')
    target=subprocess.check_output(['findmnt','-n','-o','SOURCE','--mountpoint','/mnt/immich-backup'],text=True).strip()
    if target!='/dev/sdc1' or os.path.realpath('/dev/disk/by-id/ata-WDC_WD1005FBYZ-01YCBB2_WD-WMC6M0H9UJ18-part1')!=target:raise RuntimeError('backup identity changed')
    if shutil.disk_usage(DEST.parent).free<RESERVE:raise RuntimeError('backup reserve')

def measure(p):
    s=p.lstat()
    n=1
    size=s.st_size if stat.S_ISREG(s.st_mode) else 0
    if stat.S_ISDIR(s.st_mode):
        with os.scandir(p) as it:
            for entry in it:
                c,z=measure(Path(entry.path));n+=c;size+=z
    return n,size

def plan():
    entries=[]
    # Preserve smaller critical groups before beginning historical photo subsets.
    fixed=['_Syno_TaskConfig','synobkpinfo.db','Houses','System Reports','homes','@app','music']
    for name in fixed:
        p=BASE/name
        if p.exists() or p.is_symlink():
            n,z=measure(p);entries.append(([name],n,z))
    for p in sorted((BASE/'photo').iterdir(),key=lambda p:p.name):
        n,z=measure(p);entries.append((['photo/'+p.name],n,z))
    for p in sorted(BASE.iterdir(),key=lambda p:p.name):
        if p.name not in fixed+['photo']:
            n,z=measure(p);entries.append(([p.name],n,z))
    # Conservative header allowance; writer independently enforces hard reserve.
    limit=min(CAP,shutil.disk_usage(DEST.parent).free-RESERVE)
    groups=[];used=0;pending=[];pn=pz=0
    def flush():
        nonlocal pending,pn,pz,used
        if pending:
            upper=pz+pn*4096+64*2**20
            if used+upper<=limit:
                groups.append({'paths':pending,'entries':pn,'logical':pz,'upper':upper,'state':'PENDING'})
                used+=upper
            pending=[];pn=pz=0
    for paths,n,z in entries:
        if not paths[0].startswith('photo/'):
            flush();pending=paths;pn=n;pz=z;flush();continue
        if pending and pz+z>8*GIB:flush()
        if used+z+n*4096+64*2**20>limit:continue
        pending+=paths;pn+=n;pz+=z
    flush()
    if not groups:raise RuntimeError('no safe archive group')
    return groups

def gpg_args(key,homedir,decrypt=False):
    a=['gpg','--homedir',str(homedir),'--batch','--no-tty','--pinentry-mode','loopback','--passphrase-file',str(key),'--no-symkey-cache']
    return a+(['--decrypt'] if decrypt else ['--symmetric','--cipher-algo','AES256','--compress-algo','none','--output','-'])

def archive_one(base,paths,out,key,homedir,log,capacity,report=lambda n:None):
    h=hashlib.sha256();done=0
    tar_args=['tar','--format=pax','--acls','--xattrs','--numeric-owner','--one-file-system','-C',str(base),'-cf','-','--']+paths
    with open(log,'ab') as err,open(out,'xb') as f:
        a=subprocess.Popen(tar_args,stdout=subprocess.PIPE,stderr=err)
        b=subprocess.Popen(gpg_args(key,homedir),stdin=a.stdout,stdout=subprocess.PIPE,stderr=err)
        a.stdout.close()
        try:
            while True:
                chunk=b.stdout.read(8*2**20)
                if not chunk:break
                if done+len(chunk)>capacity or shutil.disk_usage(out.parent).free<RESERVE+len(chunk):
                    raise RuntimeError('archive capacity hold')
                f.write(chunk);h.update(chunk);done+=len(chunk);report(done)
            if b.wait()!=0 or a.wait()!=0:raise RuntimeError('archive creation failed')
            f.flush();os.fsync(f.fileno())
        finally:
            b.stdout.close()
            for proc in (b,a):
                if proc.poll() is None:
                    proc.terminate()
                    try:proc.wait(timeout=15)
                    except subprocess.TimeoutExpired:proc.kill();proc.wait()
    return done,h.hexdigest()

def compare(base,out,key,homedir,log):
    with open(log,'ab') as err:
        a=subprocess.Popen(gpg_args(key,homedir,True)+[str(out)],stdout=subprocess.PIPE,stderr=err)
        b=subprocess.Popen(['tar','--acls','--xattrs','--numeric-owner','-C',str(base),'-df','-'],stdin=a.stdout,stdout=err,stderr=err)
        a.stdout.close()
        rc=b.wait();decrypt=a.wait()
        if rc or decrypt:raise RuntimeError('archive content or authentication verification failed')

def progress(groups,state,done=0,idx=0,start=None):
    verified=sum(x['logical'] for x in groups if x['state']=='VERIFIED')
    stored=sum(x.get('stored',0) for x in groups if x['state']=='VERIFIED')
    total=sum(x['logical'] for x in groups)
    n=sum(x['entries'] for x in groups if x['state']=='VERIFIED')
    t=sum(x['entries'] for x in groups)
    pct=100*verified/max(total,1)
    lines=[f'State: {state}',f'[{"#"*int(pct/2):<50}] {pct:.2f}%',
           f'Verified backup: {verified/GIB:.3f}/{total/GIB:.3f} GiB (selected data)',
           f'Verified entries: {n:,}/{t:,}',
           f'Encrypted archives stored: {stored/GIB:.3f} GiB',
           f'Current archive: {idx}/{len(groups)}; written {done/GIB:.3f} GiB',
           f'HDD free: {shutil.disk_usage(DEST.parent).free/GIB:.2f} GiB; reserve: 30 GiB',
           'Source: READ-ONLY; no source files removed']
    if start and stored>0:lines.append(f'ETA: {(total-verified)*max(time.monotonic()-start,1)/max(verified,1)/3600:.2f} h (rough)')
    p=W/'residual-progress.tmp';p.write_text('\n'.join(lines)+'\n');p.replace(W/'residual-progress.txt')

def run():
    os.umask(0o077)
    lock=open(W/'residual-backup.lock','a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    guard()
    if not KEY.is_file() or KEY.is_symlink() or stat.S_IMODE(KEY.stat().st_mode)!=0o600:raise RuntimeError('private key not established')
    homedir=W/'residual-gpg';homedir.mkdir(mode=0o700,exist_ok=True)
    DEST.mkdir(exist_ok=True)
    if DEST.is_symlink() or not DEST.is_dir():raise RuntimeError('unexpected target')
    state=W/'residual-plan.json'
    if state.exists():
        with open(state) as f:groups=json.load(f)
    else:
        if any(DEST.iterdir()):raise RuntimeError('unexpected existing archive files')
        groups=plan();atomic(state,groups)
    start=time.monotonic();progress(groups,'STARTING',start=start)
    for i,g in enumerate(groups,1):
        guard()
        if g['state']=='VERIFIED':continue
        name=f'part-{i:04d}.tar.gpg'
        partial=DEST/(name+'.partial');final=DEST/name
        if partial.exists() or final.exists():raise RuntimeError('existing archive requires review')
        stored=sum(x.get('stored',0) for x in groups if x['state']=='VERIFIED')
        capacity=min(CAP-stored,shutil.disk_usage(DEST).free-RESERVE)
        if capacity<g['upper']:
            progress(groups,'CAPACITY HOLD',idx=i,start=start);return
        last=[0.0]
        def report(n):
            if time.monotonic()-last[0]>=5:
                progress(groups,'WRITING',n,i,start);last[0]=time.monotonic()
        g['state']='WRITING';atomic(state,groups)
        n,h=archive_one(BASE,g['paths'],partial,KEY,homedir,W/'residual-private.log',capacity,report)
        progress(groups,'VERIFYING',n,i,start)
        compare(BASE,partial,KEY,homedir,W/'residual-private.log')
        # Publish without replacing any existing file. Write verification record before next archive.
        os.link(partial,final);partial.unlink()
        g.update(state='VERIFIED',stored=n,sha256=h,archive=name)
        atomic(state,groups);progress(groups,'RUNNING',n,i,start)
        print(f'ARCHIVE_VERIFIED={i} LOGICAL_BYTES={g["logical"]} STORED_BYTES={n}',flush=True)
    progress(groups,'SELECTED BACKUP COMPLETE',start=start)
    print('SELECTED_BACKUP_COMPLETE',flush=True)

def selftest():
    with tempfile.TemporaryDirectory() as t:
        root=Path(t);base=root/'source';base.mkdir();(base/'test').write_bytes(b'example backup')
        key=root/'key';key.write_text('test-only-passphrase\n');key.chmod(0o600)
        home=root/'gnupg';home.mkdir(mode=0o700)
        # For isolated tests bypass destination reserve, not production checks.
        global RESERVE
        old=RESERVE;RESERVE=0
        try:
            out=root/'sample.gpg'
            n,h=archive_one(base,['test'],out,key,home,root/'log',1024*1024)
            compare(base,out,key,home,root/'log')
            assert n==out.stat().st_size and h==hashlib.sha256(out.read_bytes()).hexdigest()
            (base/'test').write_bytes(b'different data')
            try:compare(base,out,key,home,root/'log')
            except RuntimeError:pass
            else:raise AssertionError('changed data passed comparison')
        finally:RESERVE=old
    print('BACKUP_SELFTEST=PASS')

if __name__=='__main__':
    if sys.argv[1]=='selftest':selftest()
    elif sys.argv[1]=='run':
        try:run()
        except BaseException as e:
            # Keep private path diagnostics local.
            with open(W/'residual-private.log','a') as f:
                import traceback;traceback.print_exc(file=f)
            print('BACKUP_STOPPED='+type(e).__name__,flush=True);raise SystemExit(1)
    else:raise ValueError('mode')
