#!/usr/bin/env python3
"""SSD4 cross-path verification; same-owner overlay pruning only (#2164)."""
import concurrent.futures as cf, fcntl, json, os, sqlite3, subprocess, sys, time
from pathlib import Path
import dedup as d

W=d.W
BASE=b'/mnt/ssd4-verified/Tailor_1/'
SSH=['ssh','-T','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8','-o','ServerAliveInterval=15','-o','ServerAliveCountMax=3','joshan@TowerPC.Tailor']

def records(f,prefix):
    buf=b''
    while True:
        chunk=f.read(1024*1024)
        if not chunk:break
        rows=(buf+chunk).split(b'\0');buf=rows.pop()
        for raw in rows:
            a,p=raw.split(b'\t',1)
            if not a.isdigit():p,a=a,p
            n=int(a)
            if n<0 or not p.startswith(prefix):continue
            rel=p[len(prefix):]
            try:d.parts(rel)
            except ValueError:continue
            yield rel,n
    if buf:raise ValueError('incomplete inventory')

def scope(p):
    a=p.split(b'/')
    return a[1] if len(a)>2 and a[0]==b'homes' else None

def write_progress(lines):
    p=W/'cross-progress.tmp';p.write_text('\n'.join(lines)+'\n');p.replace(W/'cross-progress.txt')

def mount_identity():
    out=subprocess.check_output(['findmnt','-rn','-t','nfs,nfs4','-o','SOURCE','--mountpoint','/mnt/synology'],text=True).strip()
    if out!='192.168.0.202:/volume1/homes':raise RuntimeError('Unexpected NAS export')
    return out

def remote_records(command,prefix):
    p=subprocess.Popen(SSH+[command],stdout=subprocess.PIPE)
    try:yield from records(p.stdout,prefix)
    finally:
        p.stdout.close()
        if p.wait()!=0:raise RuntimeError('Inventory stream failed')

def setup(db):
    db.executescript('''
      CREATE TABLE IF NOT EXISTS nas(path BLOB PRIMARY KEY,size INTEGER,scope BLOB,digest TEXT,status TEXT);
      CREATE TABLE IF NOT EXISTS jobs(path BLOB PRIMARY KEY,size INTEGER,scope BLOB,status TEXT,digest TEXT,nas_path BLOB);
      CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT);
      CREATE INDEX IF NOT EXISTS nas_size ON nas(size);
      CREATE INDEX IF NOT EXISTS nas_digest ON nas(size,digest,scope);
    ''')
    if db.execute("SELECT 1 FROM meta WHERE key='ready'").fetchone():return
    db.execute('DELETE FROM nas');db.execute('DELETE FROM jobs')
    db.execute('ATTACH DATABASE ? AS prior',(str(W/'dedup-v2.sqlite'),))
    count=db.execute("SELECT count(*) FROM prior.results WHERE status='REMOVED_OVERLAY'").fetchone()[0]
    if count!=344920:raise RuntimeError('Unexpected first pass result')
    write_progress(['State: PREPARING NAS inventory'])
    db.executemany('INSERT OR IGNORE INTO nas VALUES(?,?,?,NULL,NULL)',
        ((p,n,p.split(b'/')[0]) for p,n in remote_records('exec cat "$HOME/nas-sizes-v2.dat"',d.NAS+b'/')))
    db.execute('UPDATE nas SET digest=(SELECT digest FROM prior.results WHERE rel=nas.path AND size=nas.size),status=CASE WHEN (SELECT digest FROM prior.results WHERE rel=nas.path AND size=nas.size) IS NOT NULL THEN \'CACHED\' END')
    write_progress(['State: PREPARING SSD inventory'])
    # Do not rescan paths already removed. Keep same-path mismatches in the new candidate set.
    def candidates():
        for p,n in remote_records('sudo -n /usr/bin/cat /mnt/ssd4-repair/ssd4-sizes.dat',BASE):
            if p.startswith(b'homes/') and db.execute("SELECT 1 FROM prior.results WHERE rel=? AND status='REMOVED_OVERLAY'",(p[6:],)).fetchone():continue
            if db.execute('SELECT 1 FROM nas WHERE size=? LIMIT 1',(n,)).fetchone():
                yield p,n,scope(p)
    db.executemany('INSERT OR IGNORE INTO jobs VALUES(?,?,?,NULL,NULL,NULL)',candidates())
    db.commit()
    db.execute('DETACH DATABASE prior')
    db.execute('CREATE INDEX IF NOT EXISTS jobs_size ON jobs(size)')
    db.execute('CREATE INDEX IF NOT EXISTS jobs_status ON jobs(status)')
    db.execute("INSERT INTO meta VALUES('ready','yes')");db.commit()

def progress(db,state,start,initial):
    groups=db.execute("SELECT coalesce(status,'PENDING'),count(*),coalesce(sum(size),0) FROM jobs GROUP BY status").fetchall()
    total=sum(c for s,c,z in groups);totalbytes=sum(z for s,c,z in groups)
    done=sum(c for s,c,z in groups if s not in ('PENDING','VERIFIED'))
    checked=sum(z for s,c,z in groups if s not in ('PENDING','VERIFIED'))
    removed=sum(z for s,c,z in groups if s=='REMOVED_OVERLAY')
    matched=sum(z for s,c,z in groups if s.startswith('MATCH_') or s in ('VERIFIED','REMOVED_OVERLAY','OVERLAY_RESERVE_HOLD'))
    pct=100*done/max(total,1);rate=(done-initial)/max(time.monotonic()-start,1)
    eta=(total-done)/rate/3600 if rate>0 else None
    nasdone,nastotal=db.execute("SELECT count(status),count(*) FROM nas WHERE size IN (SELECT size FROM jobs)").fetchone()
    lines=[f'State: {state}',f'Cross-path: [{"#"*int(pct/2):<50}] {pct:.2f}%',
           f'NAS index: {nasdone:,}/{nastotal:,}',f'Files compared: {done:,}/{total:,}',
           f'Candidate data checked: {checked/2**30:.3f}/{totalbytes/2**30:.3f} GiB',
           f'Content verified: {matched/2**30:.3f} GiB',f'Removed from overlay: {removed/2**30:.3f} GiB',
           'Physical source: READ-ONLY',
           'ETA (comparison phase): '+(f'{eta:.2f} hours' if eta is not None else 'calculating')]
    lines.extend(f'{s}: {c:,} files / {z/2**30:.3f} GiB' for s,c,z in groups)
    write_progress(lines)

def controller():
    W.mkdir(mode=0o700,parents=True,exist_ok=True)
    lock=open(W/'job.lock','a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    os.umask(0o077)
    mount=mount_identity()
    db=sqlite3.connect(W/'cross-v1.sqlite',timeout=30)
    db.execute('PRAGMA journal_mode=WAL');db.execute('PRAGMA synchronous=FULL')
    setup(db)
    start=time.monotonic()
    initial=db.execute("SELECT count(*) FROM jobs WHERE status IS NOT NULL AND status!='VERIFIED'").fetchone()[0]
    with cf.ThreadPoolExecutor(max_workers=d.WORKERS) as pool:
        # Hash previously unindexed NAS paths only when their size exists in remaining SSD data.
        while True:
            if mount_identity()!=mount:raise RuntimeError('NAS mount changed')
            batch=db.execute("SELECT path,size FROM nas WHERE status IS NULL AND size IN (SELECT size FROM jobs) LIMIT ?",(d.BATCH,)).fetchall()
            if not batch:break
            hashes=list(pool.map(lambda j:d.digest(d.NAS,*j),batch))
            db.executemany('UPDATE nas SET status=?,digest=? WHERE path=?',((s,h,p) for (p,n),(s,h,st) in zip(batch,hashes)))
            db.commit();progress(db,'INDEXING NAS',start,initial)
        start=time.monotonic();progress(db,'STARTING COMPARISON',start,initial)
        proc=subprocess.Popen(SSH+['exec "$HOME/.local/state/ssd4-recovery/cross-worker.sh"'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1)
        def send(x):proc.stdin.write(json.dumps(x,separators=(',',':'))+'\n');proc.stdin.flush()
        def recv():
            line=proc.stdout.readline()
            if not line:raise RuntimeError('Tower worker disconnected')
            return json.loads(line)
        try:
            while True:
                if mount_identity()!=mount:raise RuntimeError('NAS mount changed')
                batch=db.execute("SELECT path,size,scope,status FROM jobs WHERE status IS NULL OR status='VERIFIED' LIMIT ?",(d.BATCH,)).fetchall()
                if not batch:break
                send({'op':'hash','jobs':[[d.enc(p),n] for p,n,sc,old in batch]})
                th=recv()
                if len(th)!=len(batch):raise RuntimeError('worker response shape')
                matches=[]
                for i,((p,n,sc,old),(status,h,stamp)) in enumerate(zip(batch,th)):
                    target=None
                    if status!='OK':
                        status='MATCH_RETAINED_PRUNE_ACK_UNKNOWN' if old=='VERIFIED' else 'SSD_'+status
                    else:
                        # Same-owner targets first. Never remove cross-owner or historic shared-folder data.
                        options=db.execute('SELECT path,scope FROM nas WHERE size=? AND digest=? ORDER BY CASE WHEN scope=? THEN 0 ELSE 1 END LIMIT 32',(n,h,sc)).fetchall()
                        status='NO_MATCH'
                        for np,ns in options:
                            live=d.digest(d.NAS,np,n)
                            if live[0]!='OK' or live[1]!=h:continue
                            target=np
                            if sc is not None and sc==ns:
                                status='VERIFIED';matches.append([i,h]);break
                            status='MATCH_RETAINED_SCOPE'
                            # A same-owner match would have been first; don't re-read other owners unnecessarily.
                            break
                        if options and target is None:status='NAS_CHANGED_OR_UNREADABLE'
                    if old=='VERIFIED' and status=='MATCH_RETAINED_PRUNE_ACK_UNKNOWN':
                        db.execute('UPDATE jobs SET status=? WHERE path=?',(status,p))
                    else:
                        db.execute('UPDATE jobs SET status=?,digest=?,nas_path=? WHERE path=?',(status,h,target,p))
                db.commit()
                send({'op':'prune','matches':matches});ack=recv()
                if set(ack)!=set(str(i) for i,h in matches):raise RuntimeError('prune acknowledgement shape')
                for i,h in matches:
                    status=ack[str(i)]
                    if status not in ('REMOVED_OVERLAY','SOURCE_CHANGED','MATCH_RETAINED_PERMISSION_OR_IO','OVERLAY_RESERVE_HOLD'):raise RuntimeError('unknown prune outcome')
                    if status=='SOURCE_CHANGED':status='MATCH_RETAINED_SOURCE_CHANGED'
                    db.execute('UPDATE jobs SET status=? WHERE path=?',(status,batch[i][0]))
                db.commit();progress(db,'COMPARING',start,initial)
            progress(db,'COMPLETE',start,initial)
        except BaseException:
            progress(db,'STOPPED_OR_FAILED',start,initial);raise
        finally:
            proc.stdin.close()
            try:proc.wait(timeout=30)
            except subprocess.TimeoutExpired:proc.terminate();proc.wait(timeout=10)

def selftest():
    import io
    assert list(records(io.BytesIO(b'3\t/nas/user/a\0' b'/nas/user/b\t4\0'),b'/nas/'))==[(b'user/a',3),(b'user/b',4)]
    assert scope(b'homes/user/file')==b'user'
    assert scope(b'photo/file') is None
    d.selftest()
    print('CROSS_SELFTEST=PASS')

if __name__=='__main__':
    if sys.argv[1]=='worker':
        d.SRC=BASE.rstrip(b'/');d.worker()
    elif sys.argv[1]=='controller':controller()
    elif sys.argv[1]=='selftest':selftest()
    else:raise ValueError('Unknown mode')
