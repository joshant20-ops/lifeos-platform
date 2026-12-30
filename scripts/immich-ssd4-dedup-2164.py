#!/usr/bin/env python3
"""SSD4 local-only, resumable comparison and overlay pruning. Issue #2164."""
import base64, concurrent.futures as cf, hashlib, json, os, sqlite3, stat, subprocess, sys, time, tempfile, fcntl, shutil
from pathlib import Path

W=Path.home()/'.local/state/ssd4-recovery'
NAS=b'/mnt/synology'
SRC=b'/mnt/ssd4-verified/Tailor_1/homes'
OVERLAY='/mnt/ssd4-verified'
BATCH=128
WORKERS=4
RESERVE=5*2**30

def enc(x): return base64.b64encode(x).decode('ascii')
def dec(x): return base64.b64decode(x,validate=True)
def parts(rel):
    p=rel.split(b'/')
    if not p or any(x in (b'',b'.',b'..') or b'\0' in x for x in p): raise ValueError('unsafe path')
    return p

def parent(root,rel):
    p=parts(rel)
    flags=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC
    fd=os.open(root,flags)
    try:
        for x in p[:-1]:
            nxt=os.open(x,flags,dir_fd=fd)
            os.close(fd);fd=nxt
        return fd,p[-1]
    except BaseException:
        os.close(fd);raise

def sig(s):
    return [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns]

def digest(root,rel,size):
    try:
        fd,name=parent(root,rel)
        try:
            # Nonblocking prevents hanging on special objects; regular files only.
            f=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC,dir_fd=fd)
            try:
                a=os.fstat(f)
                if not stat.S_ISREG(a.st_mode) or a.st_size!=size: return ['SIZE_OR_TYPE',None,None]
                h=hashlib.sha256()
                while True:
                    b=os.read(f,2*2**20)
                    if not b:break
                    h.update(b)
                z=os.fstat(f)
                st=os.stat(name,dir_fd=fd,follow_symlinks=False)
                if sig(a)!=sig(z) or sig(a)!=sig(st): return ['CHANGED',None,None]
                return ['OK',h.hexdigest(),sig(z)]
            finally:os.close(f)
        finally:os.close(fd)
    except (OSError,ValueError) as e:
        return ['READ_ERROR',None,None]

def unlink_verified(root,rel,expected,expected_digest):
    fd,name=parent(root,rel)
    try:
        f=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC,dir_fd=fd)
        try:
            s=os.fstat(f)
            if not stat.S_ISREG(s.st_mode) or sig(s)!=expected: return 'SOURCE_CHANGED'
            h=hashlib.sha256()
            while True:
                b=os.read(f,2*2**20)
                if not b:break
                h.update(b)
            if h.hexdigest()!=expected_digest or sig(os.fstat(f))!=expected: return 'SOURCE_CHANGED'
            if sig(os.stat(name,dir_fd=fd,follow_symlinks=False))!=expected: return 'SOURCE_CHANGED'
            os.unlink(name,dir_fd=fd)
            return 'REMOVED_OVERLAY'
        finally:os.close(f)
    finally:os.close(fd)

def guard():
    for x in ('sdb','sdb1'):
        if Path('/sys/class/block/'+x+'/ro').read_text().strip()!='1':
            raise RuntimeError('PHYSICAL_PROTECTION_LOST')
    mount=subprocess.check_output(['findmnt','-n','-o','SOURCE,OPTIONS','--mountpoint',OVERLAY],text=True).strip().split()
    if len(mount)!=2 or mount[0]!='/dev/nbd0' or 'rw' not in mount[1].split(','):
        raise RuntimeError('OVERLAY_MOUNT_CHANGED')
    if os.stat(OVERLAY).st_dev!=os.stat('/dev/nbd0').st_rdev:
        raise RuntimeError('OVERLAY_DEVICE_CHANGED')

def reply(x):
    print(json.dumps(x,separators=(',',':')),flush=True)

def worker():
    guard()
    with cf.ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for line in sys.stdin:
            r=json.loads(line)
            if r.get('op')!='hash' or len(r.get('jobs',[]))>BATCH: raise ValueError('invalid request')
            jobs=[(dec(p),int(n)) for p,n in r['jobs']]
            for p,n in jobs:
                parts(p)
                if n<0:raise ValueError('negative size')
            guard()
            results=list(pool.map(lambda j:digest(SRC,*j),jobs))
            reply(results)
            message=json.loads(sys.stdin.readline())
            if message.get('op')!='prune':raise ValueError('expected prune')
            guard()
            # Only same-batch verified source digests may be pruned, on the overlay.
            actions={}
            for i,h in message.get('matches',[]):
                if type(i)!=int or not 0<=i<len(jobs) or i in actions:raise ValueError('invalid index')
                status,actual,stamp=results[i]
                if status!='OK' or h!=actual:raise ValueError('unverified prune')
                if shutil.disk_usage('/mnt/ssd4-repair').free<RESERVE:
                    actions[i]='OVERLAY_RESERVE_HOLD';continue
                try: actions[i]=unlink_verified(SRC,jobs[i][0],stamp,h)
                except OSError: actions[i]='MATCH_RETAINED_PERMISSION_OR_IO'
            reply(actions)

def load_candidates():
    data=(W/'candidates.dat').read_bytes()
    if not data.endswith(b'\0'):raise ValueError('truncated manifest')
    seen=set();out=[]
    for x in data[:-1].split(b'\0'):
        a,b=x.split(b'\t',1)
        n,p=(int(a),b) if a.isdigit() else (int(b),a)
        if n<0 or not p.startswith(NAS+b'/'):raise ValueError('invalid candidate')
        rel=p[len(NAS)+1:];parts(rel)
        if rel not in seen:
            seen.add(rel);out.append((rel,n))
    if not out:raise ValueError('empty manifest')
    return out

def atomic_progress(lines):
    p=W/'progress.tmp'
    p.write_text('\n'.join(lines)+'\n')
    p.replace(W/'progress.txt')

def controller():
    W.mkdir(mode=0o700,parents=True,exist_ok=True)
    lock=open(W/'job.lock','a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    jobs=load_candidates()
    db=sqlite3.connect(W/'dedup-v2.sqlite',timeout=30)
    db.execute('PRAGMA journal_mode=WAL')
    db.execute('PRAGMA synchronous=FULL')
    db.execute('CREATE TABLE IF NOT EXISTS results(rel BLOB PRIMARY KEY, size INTEGER, status TEXT, digest TEXT, checked INTEGER)')
    db.commit()
    # On restart, only finished outcomes are skipped; VERIFIED means prune not acknowledged.
    prior={p:s for p,s in db.execute('SELECT rel,status FROM results')}
    previous_digest={p:h for p,h in db.execute("SELECT rel,digest FROM results WHERE status='VERIFIED'")}
    pending=[j for j in jobs if prior.get(j[0]) in (None,'VERIFIED')]
    total=len(jobs);total_size=sum(n for p,n in jobs)
    started=time.monotonic();initial=total-len(pending)
    def progress(state):
        groups=db.execute('SELECT status,count(*),coalesce(sum(size),0) FROM results GROUP BY status').fetchall()
        completed=sum(c for s,c,z in groups if s!='VERIFIED')
        matched=sum(z for s,c,z in groups if s.startswith('MATCH_') or s in ('VERIFIED','REMOVED_OVERLAY','OVERLAY_RESERVE_HOLD'))
        removed=sum(z for s,c,z in groups if s=='REMOVED_OVERLAY')
        read=sum(z for s,c,z in groups if s!='VERIFIED')
        done_now=max(completed-initial,0)
        elapsed=max(time.monotonic()-started,0.01)
        pct=100*completed/total
        eta=(total-completed)*elapsed/done_now/3600 if done_now>0 else None
        lines=[f'State: {state}',f'[{"#"*int(pct/2):<50}] {pct:5.2f}%',
               f'Files compared: {completed:,}/{total:,}',
               f'Candidate data checked: {read/2**30:.2f}/{total_size/2**30:.2f} GiB',
               f'Content verified: {matched/2**30:.3f} GiB',
               f'Removed from overlay: {removed/2**30:.3f} GiB (logical file bytes)',
               'Physical source: READ-ONLY (no physical deletion)',
               'ETA: '+(f'{eta:.2f} hours (approximate)' if eta is not None else 'calculating')]
        for s,c,z in groups:lines.append(f'{s}: {c:,} files / {z/2**30:.3f} GiB')
        atomic_progress(lines)
    progress('STARTING')
    if not pending:progress('COMPLETE');return
    command=['ssh','-T','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8','-o','ServerAliveInterval=15','-o','ServerAliveCountMax=3','joshan@TowerPC.Tailor',
             'exec "$HOME/.local/state/ssd4-recovery/worker.sh"']
    def nas_mount():
        out=subprocess.check_output(['findmnt','-rn','-t','nfs,nfs4','-o','SOURCE','--mountpoint','/mnt/synology'],text=True).strip()
        if not out.endswith(':/volume1/homes') or '\n' in out:raise RuntimeError('Unexpected NAS mount')
        return out
    mount_identity=nas_mount()
    proc=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1)
    def send(obj):
        proc.stdin.write(json.dumps(obj,separators=(',',':'))+'\n');proc.stdin.flush()
    def recv():
        s=proc.stdout.readline()
        if not s:raise RuntimeError('Tower worker disconnected')
        return json.loads(s)
    try:
        with cf.ThreadPoolExecutor(max_workers=WORKERS) as pool:
            for offset in range(0,len(pending),BATCH):
                if nas_mount()!=mount_identity:raise RuntimeError('NAS mount changed')
                batch=pending[offset:offset+BATCH]
                send({'op':'hash','jobs':[[enc(p),n] for p,n in batch]})
                nh=list(pool.map(lambda j:digest(NAS,*j),batch))
                th=recv()
                if len(th)!=len(batch):raise RuntimeError('worker response shape')
                matches=[]
                for i,((rel,n),a,b) in enumerate(zip(batch,nh,th)):
                    if a[0]!='OK':status='NAS_'+a[0]
                    elif b[0]!='OK':
                        status=('MATCH_RETAINED_PRUNE_ACK_UNKNOWN' if prior.get(rel)=='VERIFIED' and a[1]==previous_digest.get(rel) else 'SSD_'+b[0])
                    elif a[1]!=b[1]:status='HASH_MISMATCH'
                    else:
                        status='VERIFIED';matches.append([i,a[1]])
                    # Durable verification record precedes any overlay unlink.
                    db.execute('INSERT OR REPLACE INTO results VALUES(?,?,?,?,?)',(rel,n,status,a[1],int(time.time())))
                db.commit()
                send({'op':'prune','matches':matches})
                ack=recv()
                if set(ack)!=set(str(i) for i,h in matches):raise RuntimeError('prune acknowledgement shape')
                for i,h in matches:
                    rel,n=batch[i]
                    status=ack[str(i)]
                    if status not in ('REMOVED_OVERLAY','SOURCE_CHANGED','MATCH_RETAINED_PERMISSION_OR_IO','OVERLAY_RESERVE_HOLD'):
                        raise RuntimeError('unknown prune outcome')
                    if status=='SOURCE_CHANGED':status='MATCH_RETAINED_SOURCE_CHANGED'
                    db.execute('UPDATE results SET status=? WHERE rel=?',(status,rel))
                db.commit()
                progress('RUNNING')
        progress('COMPLETE')
    except BaseException:
        progress('STOPPED_OR_FAILED')
        raise
    finally:
        if proc.stdin:
            try:proc.stdin.close()
            except OSError:pass
        try:
            proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait(timeout=10)

def selftest():
    with tempfile.TemporaryDirectory() as t:
        r=os.fsencode(t);a=Path(t)/'a';a.write_bytes(b'hello')
        st,h,s=digest(r,b'a',5)
        assert st=='OK' and h==hashlib.sha256(b'hello').hexdigest()
        assert digest(r,b'a',4)[0]=='SIZE_OR_TYPE'
        (Path(t)/'link').symlink_to(a)
        assert digest(r,b'link',5)[0]=='READ_ERROR'
        assert digest(r,b'../a',5)[0]=='READ_ERROR'
        a.write_bytes(b'world')
        assert unlink_verified(r,b'a',s,h)=='SOURCE_CHANGED'
        assert a.exists()
        _,h,s=digest(r,b'a',5)
        assert unlink_verified(r,b'a',s,h)=='REMOVED_OVERLAY'
        assert not a.exists()
    print('DEDUP_SELFTEST=PASS')

if __name__=='__main__':
    {'worker':worker,'controller':controller,'selftest':selftest}[sys.argv[1]]()
