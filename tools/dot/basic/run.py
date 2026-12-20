"""QE Night basic controls. One numbered slot at a time; no saved slot reuse."""
import argparse, csv, datetime as dt, fcntl, hashlib, json, os, re, shutil, statistics as stats, subprocess as sp, sys, time
from pathlib import Path
from zoneinfo import ZoneInfo
HERE=Path(__file__).resolve().parent
NIGHT=HERE.parent.parent
INPUT=NIGHT/'codex/input180'
sys.path.insert(0,str(INPUT))
import qe
H=Path.home()
LAB=qe.LAB
APP=Path.home()/'ForthTap-QE-Lab/build/local/ForthTap.app'
STOCK=Path('/Applications/ForthTap.app')
MODULE=H/'Library/Application Support/Adobe/Lightroom/Modules/ForthTap.lrplugin'
CASES=('Q1a','Q2a','Q3a','Q1b','Q2b','Q3b')
SIDES=('LR','FT')
COMMIT='9a48d6b13726928b6fa93bdffca3ae0011db68d9'
CUTOFF=dt.datetime(2026,12,20,6,tzinfo=dt.timezone.utc)
SPEC='basic-180-461-v-468-r1'
def need(ok,msg):
    if not ok: raise RuntimeError(msg)
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def jsonget(p): return json.loads(p.read_text())
def output(p,x): 
    with p.open('x') as f:
        json.dump(x,f,indent=2,allow_nan=False); f.write('\n'); f.flush(); os.fsync(f.fileno())
def route(case,side): return INPUT/'routes'/f'{case}-{side}.json'
def run(*args,timeout=50):
    a=sp.run(list(map(str,args)),capture_output=True,text=True,timeout=timeout)
    return dict(code=a.returncode,stdout=a.stdout,stderr=a.stderr)
def ok(r): return r['code']==0
def version(app):return run('/usr/libexec/PlistBuddy','-c','Print CFBundleShortVersionString',app/'Contents/Info.plist')['stdout'].strip()
def tree(root):
    need(root.is_dir() and not root.is_symlink(),'missing module or symlink')
    paths=list(root.rglob('*')); need(not any(p.is_symlink() for p in paths),'module symlink')
    return {str(p.relative_to(root)):sha(p) for p in paths if p.is_file()}
def init(out):
    manifest=INPUT/'MANIFEST.sha256'
    need(ok(run('/bin/zsh','-c','cd "$1" && /usr/bin/shasum -c MANIFEST.sha256','_',INPUT)),'Codex input manifest mismatch')
    anchored=[Path(__file__),HERE/'METHOD-RU.md',manifest,INPUT/'qe.py',qe.BIN]
    for c in CASES:
        for s in SIDES:
            f=route(c,s); qe.validate(c,s,jsonget(f)); anchored.append(f)
    for name in ('Undo','CheckNeutral'):
        anchored.append(out/name)
    anchored.extend([out/'fixtures.sha256',out/'observer.sha256',out/'RESTORE-RU.md'])
    need(all(p.is_file() and not p.is_symlink() for p in anchored),'not ready: exact helpers, fixture/observer manifests and restoration plan required')
    need((APP.parent.parent/'commit.txt').read_text().strip()==COMMIT,'candidate commit receipt')
    need(version(APP)=='0.9.468' and version(STOCK)=='0.9.461','expected versions')
    need(ok(run('/usr/bin/codesign','--verify','--deep','--strict',APP)) and ok(run('/usr/bin/codesign','--verify','--deep','--strict',STOCK)),'signature verification')
    output(out/'protocol.json',dict(spec=SPEC,commit=COMMIT,hashes={str(p):sha(p) for p in anchored},
        candidateExeSHA=sha(APP/'Contents/MacOS/ForthTap'),candidateModule=tree(APP/'Contents/Resources/ForthTap.lrplugin'),
        stockModule=tree(STOCK/'Contents/Resources/ForthTap.lrplugin'),build='0.9.468',catalog=str(LAB/'Verification-QA.lrcat')))
def dry():
    checks=[]
    for c in CASES:
        ctr=[]
        for s in SIDES:
            p=route(c,s); data=jsonget(p); qe.validate(c,s,data); ctr.append(data['center'])
            t=run(qe.BIN,'--simulate',p)
            need(ok(t),f'{p.name} simulation: {t}')
            ev=json.loads(t['stdout'])
            rates=[e['actualPace'] for e in ev if e['action']=='arrive']
            need(ev[0]['synthetic'] is True and ev[0]['protocolID']==qe.PROTOCOL and ev[-1]['action']=='end' and rates and
                all(abs(v-180)<1e-6 for v in rates+[qe.pace(ev)]),'synthetic trace')
            checks.append((c,s,len(rates),p.name,sha(p)))
        need(ctr[0]==ctr[1],'unmatched center')
    print(*checks,sep='\n')
def datafiles(out,c,phase,s):
    return [out/f'{phase}-{c}-{s}-{i:02d}.json' for i in range(1,4 if phase=='cal' else 11)]
def rows(out,c,phase,s):
    return [jsonget(p) if p.is_file() else {} for p in datafiles(out,c,phase,s)]
def hit(row):return row.get('status')=='hit'
def evidence_seen(row):return row.get('status') in ('hit','miss','blocked','uncertain')
def slot(out,case,side,phase,i):
    q=case[:2]; name=f'{phase}-{case}-{side}-{i:02d}'; p=out/(name+'.json')
    policy=jsonget(out/'protocol.json')
    need(policy['spec']==SPEC and policy['commit']==COMMIT,'wrong frozen protocol')
    need(all(sha(Path(k))==v for k,v in policy['hashes'].items()),'frozen protocol changed')
    need(re.search(r'^ACK QE19-2155\b',(NIGHT/'codex/ACK.txt').read_text()),'Codex ACK missing')
    need(dt.datetime.now(CUTOFF.tzinfo)<CUTOFF and not (NIGHT/'dot/DONE.md').exists(),'live deadline/done')
    need(shutil.disk_usage(out).free>=1024**3,'free space below 1 GiB')
    need(len((out/'fixtures.sha256').read_text().splitlines())==121 and ok(run('/usr/bin/shasum','-c',out/'fixtures.sha256')),'synthetic fixtures')
    need(len((out/'observer.sha256').read_text().splitlines())==2 and ok(run('/usr/bin/shasum','-c',out/'observer.sha256')),'observer identity')
    need(ok(run('/usr/bin/codesign','--verify','--deep','--strict',APP)) and sha(APP/'Contents/MacOS/ForthTap')==policy['candidateExeSHA'],'candidate identity')
    previous=rows(out,case,phase,side)
    need([j+1 for j,r in enumerate(previous) if r]==list(range(1,i)),'wrong slot order')
    cal={s:rows(out,case,'cal',s) for s in SIDES}
    if phase=='formal':
        need(all(sum(map(hit,rr))>=2 and all(rr) for rr in cal.values()),'no bilateral calibration')
        left,right=[rows(out,case,'formal',s) for s in SIDES]
        need(sum((bool(a) and not hit(a)) or (bool(b) and not hit(b)) for a,b in zip(left,right))<3,'three lost pairs')
    started=out/(name+'.started')
    need(not started.exists() and not p.exists(),'do not reuse a slot')
    before_cal=[r['before'] for v in cal.values() for r in v if hit(r)]
    recv=dict(protocol=qe.PROTOCOL,side=side,id=case,index=i,phase=phase,route=jsonget(route(case,side)),status='blocked',env=[])
    def sec():
        need((LAB/'Verification-QA.lrcat.lock').is_file(),'test catalog lock absent')
        ps=sp.check_output(['/bin/ps','-ax','-o','comm='],text=True).splitlines()
        ft=[s for s in ps if s.endswith('/Contents/MacOS/ForthTap')]
        if side=='FT':
            need(ft==[str(APP/'Contents/MacOS/ForthTap')] and tree(MODULE)==policy['candidateModule'],'candidate app/module mismatch')
        else:
            need(not ft and tree(MODULE)==policy['stockModule'],'native block: app active or wrong module on disk')
            proofs=[out/f'LR-disabled-{n}.ax.txt' for n in (1,2)]
            need(all(a.is_file() and not a.is_symlink() and 0<=time.time()-a.stat().st_mtime<1800 and
                str(MODULE) in a.read_text() and 'This plug-in is currently disabled.' in a.read_text() for a in proofs)
                and proofs[0].stat().st_mtime_ns!=proofs[1].stat().st_mtime_ns,'native disabled proof missing or stale')
            recv['nativeProofs']=[dict(sha=sha(a),mtime=a.stat().st_mtime) for a in proofs]
        a=run(qe.BIN,'--preflight',timeout=12); b=run(out/'CheckNeutral',timeout=10)
        recv['env'].append([a,b])
        need(ok(a) and ok(b),'window, permissions or neutral input preflight')
    def snap():
        snap=qe.snapshot(q)
        need(snap['photo']==0,'wrong selected synthetic fixture')
        return snap
    sec()
    before=recv['before']=snap(); recv['before2']=snap()
    need(before==recv['before2'] and abs(before['value'])<1e-8 and all(a==before for a in before_cal),'original required baseline not stable')
    expected=out/(name+'-layout.json')
    lease=jsonget(expected)
    need(lease.get('visible')==(case[-1]=='a') and 0<=time.time()-lease.get('epoch',0)<1800 and
        isinstance(lease.get('evidence'),str) and (out/lease['evidence']).is_file() and sha(out/lease['evidence'])==lease.get('sha256') and
        (lease.get('case'),lease.get('side'),lease.get('phase'),lease.get('index'))==(case,side,phase,i),'layout evidence missing or stale')
    counterpart={'Q2':'Q3','Q3':'Q2'}.get(q)
    def other():
        if not counterpart:return None
        a,b=[qe.snapshot(counterpart) for _ in range(2)]
        need(a==b and a['photo']==0 and a['value']==0,'WB other axis not stable and zero')
        return a['value']
    recv['otherBefore']=other()
    recv['layout']=lease
    need(dt.datetime.now(CUTOFF.tzinfo)<CUTOFF,'live cutoff before starting')
    with started.open('x') as f: f.write(time.strftime('%FT%TZ',time.gmtime())+'\n')
    try:
        a=run(qe.BIN,'--armed',route(case,side),q)
        recv.update(runnerExit=a['code'],runnerMessage=a['stderr'],raw=a['stdout'])
        ev=recv['events']=json.loads(a['stdout'] or '[]')
        after=recv['after']=snap();recv['after2']=snap()
        recv['otherAfter']=other()
        need(after==recv['after2'] and after['protected']==before['protected'],'unstable or unexpected Develop change; stop without Undo')
        sec()
        if after!=before:
            need(any(e['action'] in ('partial','arrive') for e in ev),'no input trace to justify a reset')
            z=run(out/'Undo',qe.BIN,timeout=15); recv['undo']=z
            time.sleep(.65)
        else: z=dict(code=0);recv['undo']=None
        x=snap();y=snap();recv['reset']=[x,y]
        sec()
        need(x==y==before,'reset mismatch')
        need(ok(z),'undo helper refused; no retry')
        need(ok(a),'input runner refused; review before resuming the next unused slot')
        qe.evidence(dict(recv,seconds=ev[-1]['seconds']))
        recv['status']='miss'
        rate=[e['distance']/e['elapsed'] for e in ev if e['action']=='arrive']
        recv['segments']=rate;recv['pathPace']=qe.pace(ev)
        need(all(176.4<=v<=183.6 for v in rate+[recv['pathPace']]),'speed outside ±2%')
        need(abs(after['value']-qe.TARGET[q])<1e-8,'target missed')
        recv.update(status='hit',seconds=ev[-1]['seconds'])
    except Exception as e:
        recv['error']=str(e)
        if recv['status']=='blocked':raise
    finally:
        output(p,recv)
        print(name,recv['status'],recv.get('error',''),flush=True)
def score(out):
    print('condition,cal_LR,cal_FT,formal_LR,formal_FT,valid_pairs,LR_s,FT_s,LR-FT_s,less_pct,LR_div_FT')
    for c in CASES:
        cl,cf=[rows(out,c,'cal',s) for s in SIDES]
        lr,ft=[rows(out,c,'formal',s) for s in SIDES]
        pairs=[(l['seconds'],f['seconds']) for l,f in zip(lr,ft) if hit(l) and hit(f)]
        nums=['']*5
        if len(pairs)>=8 and all(lr) and all(ft) and sum(map(hit,cl))>=2 and sum(map(hit,cf))>=2:
            l,f=map(stats.median,zip(*pairs));nums=[l,f,l-f,100*(l-f)/l,l/f]
        print(*[c,sum(map(hit,cl)),sum(map(hit,cf)),sum(map(bool,lr)),sum(map(bool,ft)),len(pairs),*nums],sep=',')
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('action',choices=['dry','freeze','slot','score'])
    a.add_argument('out',nargs='?',type=Path)
    a.add_argument('--case',choices=CASES);a.add_argument('--side',choices=SIDES);a.add_argument('--phase',choices=['cal','formal']);a.add_argument('--index',type=int)
    args=a.parse_args()
    if args.action=='dry': dry();sys.exit()
    out=args.out.resolve()
    need(out.is_dir() and out.parent==NIGHT/'runs','use a direct child of runs/')
    if args.action=='score': score(out);sys.exit()
    with (NIGHT/'dot/live-operator.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if args.action=='freeze':init(out)
        else:
            need(args.case and args.phase and args.side and args.index and 1<=args.index<=(3 if args.phase=='cal' else 10),'bad slot')
            slot(out,args.case,args.side,args.phase,args.index)
