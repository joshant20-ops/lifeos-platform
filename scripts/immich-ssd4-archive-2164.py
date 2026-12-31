#!/usr/bin/env python3
"""Archive only the 15 first-pass mismatches in Joshan's NAS home (#2164)."""
import fcntl, hashlib, json, os, sqlite3, stat, subprocess, sys, tempfile
import dedup as d

DEST=b'Joshan/duplicates/'
LIMIT=150

def validate(jobs):
    if len(jobs)!=15 or sum(n for p,n in jobs)!=LIMIT or len({p for p,n in jobs})!=15:
        raise ValueError('unexpected mismatch manifest')
    for p,n in jobs:
        d.parts(p)
        if not p.startswith(b'Joshan/') or n<0 or n>LIMIT:raise ValueError('unexpected scope')

def read_small(p,n):
    fd,name=d.parent(d.SRC,p)
    try:
        f=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
        try:
            s=os.fstat(f)
            if not stat.S_ISREG(s.st_mode) or s.st_size!=n:raise ValueError('source changed')
            data=os.read(f,n+1)
            if len(data)!=n or d.sig(os.fstat(f))!=d.sig(s) or d.sig(os.stat(name,dir_fd=fd,follow_symlinks=False))!=d.sig(s):
                raise ValueError('source changed during read')
            return data,d.sig(s)
        finally:os.close(f)
    finally:os.close(fd)

def mkdir_parent(root,rel):
    parts=d.parts(rel)
    flags=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC
    fd=os.open(root,flags)
    try:
        for p in parts[:-1]:
            try:os.mkdir(p,0o700,dir_fd=fd)
            except FileExistsError:pass
            nxt=os.open(p,flags,dir_fd=fd)
            os.close(fd);fd=nxt
        return fd,parts[-1]
    except BaseException:
        os.close(fd);raise

def put(root,rel,data):
    h=hashlib.sha256(data).hexdigest()
    fd,name=mkdir_parent(root,rel)
    try:
        try:
            f=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600,dir_fd=fd)
        except FileExistsError:
            if d.digest(root,rel,len(data))[:2]!=['OK',h]:raise ValueError('destination conflict')
        else:
            with os.fdopen(f,'wb') as f:
                f.write(data);f.flush();os.fsync(f.fileno())
            os.fsync(fd)
    finally:os.close(fd)
    if d.digest(root,rel,len(data))[:2]!=['OK',h]:raise ValueError('destination verification failed')
    return h

def worker():
    d.guard()
    jobs=[(d.dec(p),int(n)) for p,n in json.loads(sys.stdin.readline())]
    validate(jobs)
    results=[read_small(p,n) for p,n in jobs]
    d.reply([d.enc(data) for data,s in results])
    hashes=json.loads(sys.stdin.readline())
    if hashes!=[hashlib.sha256(b).hexdigest() for b,s in results]:raise ValueError('invalid verification')
    d.guard()
    if d.shutil.disk_usage('/mnt/ssd4-repair').free<d.RESERVE:raise RuntimeError('overlay reserve')
    outcomes=[]
    for (p,n),(b,s),h in zip(jobs,results,hashes):
        outcomes.append(d.unlink_verified(d.SRC,p,s,h))
    d.reply(outcomes)

def controller():
    os.umask(0o077)
    lock=open(d.W/'job.lock','a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    old=sqlite3.connect((d.W/'dedup-v2.sqlite').as_uri()+'?mode=ro',uri=True)
    jobs=old.execute("SELECT rel,size FROM results WHERE status='HASH_MISMATCH' ORDER BY rel").fetchall()
    validate(jobs)
    mount=subprocess.check_output(['findmnt','-rn','-t','nfs,nfs4','-o','SOURCE','--mountpoint','/mnt/synology'],text=True).strip()
    if mount!='192.168.0.202:/volume1/homes':raise RuntimeError('NAS mount mismatch')
    if d.shutil.disk_usage('/mnt/synology').free<45*2**30:raise RuntimeError('NAS reserve')
    db=sqlite3.connect(d.W/'mismatch-archive.sqlite')
    db.execute('PRAGMA synchronous=FULL')
    db.execute('CREATE TABLE IF NOT EXISTS archive(source BLOB PRIMARY KEY,destination BLOB,size INTEGER,digest TEXT,status TEXT)')
    db.commit()
    existing=db.execute('SELECT count(*) FROM archive').fetchone()[0]
    if existing:raise RuntimeError('Prior archive evidence exists; inspect before retry')
    ssh=['ssh','-T','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8','joshan@TowerPC.Tailor','exec "$HOME/.local/state/ssd4-recovery/archive-worker.sh"']
    proc=subprocess.Popen(ssh,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1)
    def send(x):proc.stdin.write(json.dumps(x)+'\n');proc.stdin.flush()
    def recv():
        s=proc.stdout.readline()
        if not s:raise RuntimeError('worker disconnected')
        return json.loads(s)
    try:
        send([[d.enc(p),n] for p,n in jobs])
        data=[d.dec(x) for x in recv()]
        if len(data)!=len(jobs) or any(len(b)!=n for b,(p,n) in zip(data,jobs)):raise ValueError('size mismatch')
        digests=[]
        for (p,n),b in zip(jobs,data):
            dest=DEST+p[len(b'Joshan/'):]
            h=put(d.NAS,dest,b)
            db.execute('INSERT INTO archive VALUES(?,?,?,?,?)',(p,dest,n,h,'COPIED_VERIFIED'))
            db.commit();digests.append(h)
        # Re-read every archived destination before authorising any overlay pruning.
        for p,dest,n,h in db.execute('SELECT source,destination,size,digest FROM archive'):
            if d.digest(d.NAS,dest,n)[:2]!=['OK',h]:raise RuntimeError('NAS recheck failed')
        send(digests);outcomes=recv()
        if len(outcomes)!=15:raise RuntimeError('invalid prune response')
        for (p,n),status in zip(jobs,outcomes):
            db.execute('UPDATE archive SET status=? WHERE source=?',('COPIED_VERIFIED_'+status,p))
        db.commit()
        print('ARCHIVED_VERIFIED=15 BYTES=150')
        print('OVERLAY_REMOVED='+str(outcomes.count('REMOVED_OVERLAY')))
        if any(x!='REMOVED_OVERLAY' for x in outcomes):raise RuntimeError('Some source files retained')
    finally:
        proc.stdin.close()
        if proc.wait(timeout=30)!=0:raise RuntimeError('worker cleanup failed')

def selftest():
    with tempfile.TemporaryDirectory() as t:
        assert put(os.fsencode(t),b'Joshan/duplicates/a/b',b'hello')==hashlib.sha256(b'hello').hexdigest()
        put(os.fsencode(t),b'Joshan/duplicates/a/b',b'hello')
        try:put(os.fsencode(t),b'Joshan/duplicates/a/b',b'world')
        except ValueError:pass
        else:raise AssertionError('overwrote existing file')
    print('ARCHIVE_SELFTEST=PASS')

if __name__=='__main__':
    {'worker':worker,'controller':controller,'selftest':selftest}[sys.argv[1]]()
