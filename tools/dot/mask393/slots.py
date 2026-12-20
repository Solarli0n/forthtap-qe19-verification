"""QE19 Mask/Brush: fixed numbered attempts, no input through dry and audit commands."""
from pathlib import Path
import csv,fcntl,hashlib,json,math,os,re,shutil,statistics,subprocess as sp,sys,time,datetime as dt
from zoneinfo import ZoneInfo
import layout
night=layout.NIGHT; here=layout.D; out=night/'runs/mask393-468-180-v1'; basic=out.parent/'basic-468-180-v1'
sys.path[:0]=[str(night/'dot/basic'),str(night/'codex/input180')]
import run as runner
import importlib.util
spec=importlib.util.spec_from_file_location('qe393',night/'codex/mask393/qe.py')
qe=importlib.util.module_from_spec(spec);spec.loader.exec_module(qe)
assert qe.PROTOCOL=='QE-Mask393-180-v1' and qe.BIN==layout.BIN
legacy=night/'runs/mask-468-180-v1' 
req=layout.req
FT=runner.APP
SIDES=['LR','FT']
CASES=['Q5a']
PROT='c8d4d1b9a8a5a918416492308f06fdc57f9fb434904359c535071491cd5b3010'
def freeze():
    need=['LR','FT']
    objs=[json.loads((legacy/f'scale-{s}.json').read_bytes()) for s in need]
    scale=all(x.get('eligible') and len(x.get('reset',[]))==2 and all(r['raw']['value']==r['ui']['value']==0 for r in x['reset']) for x in objs)
    paths=[Path(__file__),here/'layout.py',here/'MaskField',here/'Ref-Q5.png',here/'TIMED-RU.md',
           basic/'protocol.json',basic/'fixtures.sha256',basic/'observer.sha256',
           qe.BIN,night/'codex/mask393/qe.py',night/'codex/MASK-PLAN.md']
    paths += [legacy/f'scale-{s}.json' for s in need]
    paths += [route(c,s) for c in CASES for s in SIDES]
    runner.output(out/'timed-protocol.json',dict(scale=scale,build='0.9.468',commit=runner.COMMIT,hashes={str(p):runner.sha(p) for p in paths}))
def route(c,s):
    return night/'codex/mask393/routes'/f'{c}-{s}.json'
def dry():
    for c in CASES:
        for s in SIDES:
            r=route(c,s)
            qe.validate(c,s,json.loads(r.read_bytes()))
            t=runner.run(qe.BIN,'--simulate',r)
            req(runner.ok(t),'dry refused')
            v=json.loads(t['stdout'])
            rates=[e['actualPace'] for e in v if e['action']=='arrive']
            req(v[0]['synthetic'] is True and v[0]['protocolID']==qe.PROTOCOL and v[-1]['action']=='end' and rates and
                all(abs(x-180)<1e-6 for x in rates+[qe.pace(v)]),'wrong dry trace')
            print(c,s,'dry',len(rates),runner.sha(r),flush=True)
def matrix(c,side,phase):
    n=3 if phase=='cal' else 10
    return [out/f'{phase}-{c}-{side}-{i:02}.json' for i in range(1,n+1)]
def get(p):return json.loads(p.read_bytes()) if p.is_file() else {}
def state():
    policy=get(out/'timed-protocol.json')
    req(policy.get('commit')==runner.COMMIT and all(runner.sha(Path(p))==h for p,h in policy['hashes'].items()),'timed protocol changed')
    return policy
def bound(q):
    req(dt.datetime.now(runner.CUTOFF.tzinfo)<runner.CUTOFF and not (night/'dot/DONE.md').exists(),'cutoff')
    decision=night/'codex/Q5-393-GO.md'
    req(decision.is_file() and decision.read_text().startswith('GO Q5a393 QE19-2155'),'scenario authorization gate')
def guard(s,record=None):
    if record is None:record=[]
    layout.warm()
    a=runner.run(basic/'CheckNeutral')
    record.append(a)
    req(runner.ok(a),'neutrality')
    ps=[x for x in sp.check_output(['/bin/ps','-ax','-o','comm='],text=True).splitlines() if x.endswith('/Contents/MacOS/ForthTap')]
    versions=get(basic/'protocol.json')
    if s=='LR':
        pp=[out/f'LR-disabled-{i}.ax.txt' for i in (1,2)]
        req(not ps and runner.tree(runner.MODULE)==versions['stockModule'] and
            all(p.is_file() and 0<=time.time()-p.stat().st_mtime<1800 and str(runner.MODULE) in p.read_text() and
                'Version: 0.9.461.1 Status: This plug-in is currently disabled.' in p.read_text() for p in pp),'unproven native module')
    else:
        p=out/'FT-timed-enabled.ax.txt'
        req(ps==[str(FT/'Contents/MacOS/ForthTap')] and runner.tree(runner.MODULE)==versions['candidateModule'] and
            runner.sha(FT/'Contents/MacOS/ForthTap')==versions['candidateExeSHA'] and p.is_file() and 0<=time.time()-p.stat().st_mtime<1800
            and str(runner.MODULE) in p.read_text() and 'Version: 0.9.468.1 Status: This plug-in is enabled.' in p.read_text(),'unproven test module')
def raw(q):
    s=[qe.snapshot(q) for _ in range(2)]
    req(s[0]==s[1] and s[0]['photo']==9,'unstable or wrong synthetic mask')
    if q=='Q5':req(s[0]['protected']==PROT,'one-mask protected snapshot mismatch')
    return s
def ui(q,name):
    x=[layout.read(q,out/f'{name}-ui-{i}') for i in (1,2)]
    req(x[0]['value']==x[1]['value'],'unstable UI')
    return x
def edit(s,q,value):
    guard(s)
    r=runner.run(here/'MaskField',q,value,timeout=14)
    req(runner.ok(r),'recovery control refused '+r['stderr'])
    time.sleep(.65);guard(s)
    return r
def prepare_side(s,q):
    # For Q6 only: outside timing, use explicit guarded field Size 20 from original 2.7.
    req(q=='Q6','only Q6 has setting preparation')
    bound(q);state();guard(s)
    before=raw(q)
    before_ui=ui(q,f'prepare-{q}-{s}-before')
    req(before_ui[0]['value'] in (2.7,20),'unexpected starting brush size')
    if before_ui[0]['value']!=20:edit(s,q,'20')
    after_ui=ui(q,f'prepare-{q}-{s}-after')
    req(after_ui[0]['value']==20 and raw(q)==before,'did not reach stable baseline')
    runner.output(out/f'prepare-{q}-{s}.json',dict(before=before,originalSize=before_ui[0]['value'],baseline=20))
def one(c,s,phase,i):
    q=c[:2]
    bound(q)
    policy=state()
    req(shutil.disk_usage(out).free>=1024**3,'free space')
    for f in ('fixtures.sha256','observer.sha256'):
        sp.run(['/usr/bin/shasum','-c',basic/f],check=True,stdout=sp.DEVNULL)
    req(sum(p.is_file() for p in matrix(c,s,phase))==i-1,'out of order or already occupied')
    if phase=='formal':
        req((night/'codex/Q5a393-FORMAL-GO.md').is_file(),'formal independent calibration approval required')
        req(all(len(rr:=list(map(get,matrix(c,k,'cal'))))==3 and all(rr) and sum(r.get('status')=='hit' for r in rr)>=2 for k in SIDES),'calibration incomplete')
    name=f'{phase}-{c}-{s}-{i:02}'; p=out/(name+'.json'); started=out/(name+'.started')
    req(not p.exists() and not started.exists(),'do not replace')
    r=dict(id=c,side=s,phase=phase,index=i,protocol=qe.PROTOCOL,scale=policy['scale'],status='blocked',env=[],layout=c[-1])
    q5=q=='Q5';target=.30 if q5 else 35.; baseline=0. if q5 else 20.
    guard(s,r['env'])
    b=r['before']=raw(q); b_ui=r['beforeUI']=ui(q,name+'-before')
    req(b_ui[0]['value']==baseline and (b[0]['value']==0 if q5 else True),'nonzero initial')
    if not q5:
        req(raw('Q5')[0]['value']==.11,'original mask exposure not restored for brush')
    if c.endswith('b'):
        n=50 if q5 else -1
        a=runner.run(here/'scroll-positioned/MaskScroll',n)
        req(runner.ok(a),'cannot hide control')
        r['hidden']=layout.y_label(q,out/f'{name}-hidden-label.png')
        req(r['hidden']['confidence']<.82 and raw(q)==b,'not hidden or wrong post-hide baseline')
    guard(s,r['env'])
    with started.open('x') as f:f.write(time.strftime('%FT%TZ',time.gmtime()))
    try:
        outcome=runner.run(qe.BIN,'--armed',route(c,s),q)
        ev=json.loads(outcome['stdout'] or '[]'); r.update(runnerExit=outcome['code'],runnerMessage=outcome['stderr'],events=ev,
            route=json.loads(route(c,s).read_bytes()))
        a=r['after']=raw(q)
        req(a[0]['protected']==b[0]['protected'] and (q5 or a==b),'unexpected Develop change; no automatic reset')
        guard(s,r['env'])
        if c.endswith('b') and s=='FT':
            sc=runner.run(here/'scroll-positioned/MaskScroll',-1 if q5 else 50)
            r['revealOutside']=sc;req(runner.ok(sc),'unable to reveal comparison field')
            req(raw(q)==a,'viewing field changed result')
        a_ui=r['afterUI']=ui(q,name+'-after')
        if a_ui[0]['value']!=baseline or a!=b:
            req(any(x['action'] in ('partial','arrive') for x in ev),'no input trace to justify a reset')
            r['resetAction']=edit(s,q,'0' if q5 else '20')
        else:r['resetAction']=None
        x=r['reset']=raw(q); r['resetUI']=ui(q,name+'-reset')
        req(x==b and r['resetUI'][0]['value']==baseline,'failed exact reset')
        guard(s,r['env']);req(runner.ok(outcome),'input runner refusal, preserve and stop')
        qe.evidence(dict(r,seconds=ev[-1]['seconds']))
        r['status']='miss'
        rates=[e['distance']/e['elapsed'] for e in ev if e['action']=='arrive']
        r.update(segments=rates,pathPace=qe.pace(ev))
        req(all(176.4<=n<=183.6 for n in rates+[r['pathPace']]),'speed outside ±2%')
        r['targetUI']=a_ui[0]['value']==target
        if q5:
            r['strictRaw']=abs(a[0]['value']-.075)<1e-9
            r['displayRawInBand']=abs(4*a[0]['value']-.30)<.005
        else:r['strictRaw']=True;r['displayRawInBand']=True
        req(r['targetUI'] and (r['strictRaw'] or q5 and policy['scale'] and r['displayRawInBand']),'target UI/raw mismatch')
        r.update(status='hit',seconds=ev[-1]['seconds'])
    except Exception as e:
        r['error']=str(e)
        if r['status']=='blocked':raise
    finally:
        runner.output(p,r);print(name,r['status'],r.get('error',''),flush=True)
def score():
    w=csv.writer(sys.stdout);w.writerow(['case','LR cal','FT cal','LR formal','FT formal','valid screen pairs','valid strict pairs','basis','LR s','FT s','LR - FT','less %','LR / FT'])
    for c in CASES:
        cal=[sum(get(p).get('status')=='hit' for p in matrix(c,s,'cal')) for s in SIDES]
        a,b=[list(map(get,matrix(c,s,'formal'))) for s in SIDES]
        screen=[];strict=[]
        for l,f in zip(a,b):
            if l.get('status')!='hit' or f.get('status')!='hit' or l['before']!=f['before'] or l['beforeUI'][0]['value']!=f['beforeUI'][0]['value']:continue
            if abs(4*(l['after'][0]['value']-f['after'][0]['value']))<.005:
                screen.append((l['seconds'],f['seconds']))
            if l['strictRaw'] and f['strictRaw']:
                strict.append((l['seconds'],f['seconds']))
        # Show comparable numeric rows separately; never assert equivalence from UI-level runs.
        for basis,pairs in (('strict',strict),('screen only',screen)) if c.startswith('Q5') else (('tool size',strict),):
            m=['']*5
            if len(pairs)>=8 and all(a) and all(b) and min(cal)>=2 and (basis!='strict' or all(
                sum(get(p).get('status')=='hit' and get(p).get('strictRaw') for p in matrix(c,side,'cal'))>=2 for side in SIDES)):
                l,f=map(statistics.median,zip(*pairs));m=[l,f,l-f,100*(l-f)/l,l/f]
            w.writerow([c,*cal,sum(map(bool,a)),sum(map(bool,b)),len(screen),len(strict),basis,*m])
if __name__=='__main__':
    args=sys.argv[1:]
    if args==['dry']:dry()
    elif args==['freeze']:freeze()
    elif args==['score']:score()
    else:
        with (night/'dot/live-operator.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            if args[0]=='prepare' and args[1] in SIDES and args[2]=='Q6':prepare_side(args[1],args[2])
            elif args[0]=='slot' and args[1] in CASES and args[2] in SIDES and args[3] in ('cal','formal') and 1<=int(args[4])<=(3 if args[3]=='cal' else 10):one(*args[1:4],int(args[4]))
            else:raise SystemExit('invalid arguments')
