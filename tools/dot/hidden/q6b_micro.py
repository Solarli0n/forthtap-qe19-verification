"""QE-Hidden-180-v1 Brush Size only. Never call this controller for any other condition."""
from pathlib import Path
import csv,datetime as dt,fcntl,json,shutil,statistics,subprocess as sp,sys,time
h=Path(__file__).resolve().parent
night=h.parents[1]; out=night/'runs/hidden-micro-468-180-v1'; inp=night/'codex/hidden180'
sys.path[:0]=[str(inp),str(night/'dot/mask')]
import qe
import slots as m
q='Q6'; c=q+'b'; sides=('LR','FT')
policy=out/'Q6b-protocol.json'
ms=m.here/'scroll-positioned/MaskScroll'
binsha='8afb209639b2d59049c9cdd5233e38107e9cbb37db81be3bcaf916cb9d6fc7b5'
def req(b,why):m.req(b,why)
def labels(prefix):
    a=[m.layout.read(q,out/f'{prefix}-{i}') for i in (1,2)]
    req(a[0]['value']==a[1]['value'] and all(z['detected_y']==252 for z in a),'inconsistent Size field')
    return a
def wheel(*xs):
    for x in xs:
        a=m.runner.run(ms,x);req(m.runner.ok(a),'guarded panel scroll failed')
def crop(p):return m.layout.gray(p,'708:574:4:156')
def fullmatch(a,b):
    return len(a)==len(b)==406392 and all(abs(x-y)<=1 for x,y in zip(a,b))
def match(a,b):return fullmatch(crop(a),crop(b))
def observations(s,n,which):
    p=out/f'{n}-whole-pane-{which}.png'
    m.layout.capture(p,885,122,377,387)
    return p
def pane_receipt(s,stage):
    p=out/f'{s}-Q6b-{stage}.pane.png'
    req(p.is_file(),f'missing verified {stage} fixture for {s}')
    return p
def gate(phase):
    p=night/'codex'/('Q6b-CAL-GO.md' if phase=='cal' else 'Q6b-FORMAL-GO.md')
    req(p.is_file() and p.read_text().startswith(f'GO Q6b-{phase} QE19-2155'),'independent layout/phase approval missing')
def base_paths():
    return [Path(__file__),inp/'MANIFEST.sha256',qe.BIN,Path(qe.__file__),Path(m.__file__),Path(m.layout.__file__),Path(m.runner.__file__),ms,
            *[inp/'routes'/f'{c}-{side}.json' for side in sides],
            *[pane_receipt(s,stage) for stage in ('hidden','revealed') for s in sides],
            m.out/'timed-protocol.json',m.basic/'fixtures.sha256',m.basic/'observer.sha256']
def freeze():
    req(qe.PROTOCOL=='QE-Hidden-180-v1' and m.runner.sha(qe.BIN)==binsha,'wrong hidden binary')
    p=[(inp/'routes'/f'{c}-{s}.json') for s in sides]
    for s,path in zip(sides,p):
        route=json.loads(path.read_bytes());qe.validate(c,s,route);req(route['center']==[448,330],'center')
    req((night/'codex/Q6b-MICRO-GO.md').read_text().startswith('GO Q6b-micro QE19-2155'),'new freeze not approved')
    req(not any(out.glob('*-Q6b-??-??.started')),'attempt already started')
    m.runner.output(policy,dict(protocol=qe.PROTOCOL,pace=180,tolerance=.02,stepMax=16,holdMS=100,
        sourceBuild=m.runner.COMMIT,normal=['top',-1,-1],nativeReveal=[1244,410,50],
        guide='Exact same fixed crop, 406392 grayscale pixels, every absolute difference <=1, no spatial tolerances.',
        acceptCal=2,plannedCal=3,acceptPairs=8,plannedPairs=10,hashes={str(p):m.runner.sha(p) for p in base_paths()}))
def verify():
    m.state()
    p=m.get(policy)
    req(p.get('protocol')==qe.PROTOCOL and p.get('sourceBuild')==m.runner.COMMIT
        and m.runner.sha(qe.BIN)==binsha and all(m.runner.sha(Path(k))==v for k,v in p['hashes'].items()),'hidden freeze invalid')
def records(s,phase):
    n=3 if phase=='cal' else 10
    return [out/f'{phase}-{c}-{s}-{i:02}.json' for i in range(1,n+1)]
def started(s,phase,i):
    return records(s,phase)[i-1].with_suffix('.started')
def counts(phase):
    return {s:[m.get(p) for p in records(s,phase)] for s in sides}
def lost():
    return sum(any(v.get('status') in ('miss','blocked') for v in x) for x in zip(*counts('formal').values()))
def one(side,phase,i):
    verify();gate(phase);m.bound(q);env=[];m.guard(side,env)
    if phase=='formal':
        req(all(all(x) and sum(r.get('status')=='hit' for r in x)>=2 for x in counts('cal').values()),'calibration pending')
    req(shutil.disk_usage(out).free>=1024**3,'free space')
    for f in ('fixtures.sha256','observer.sha256'):
        sp.run(['/usr/bin/shasum','-c',m.basic/f],check=True,stdout=sp.DEVNULL)
    req(sum(p.exists() for p in records(side,phase))==i-1,'out of order or occupied')
    path=records(side,phase)[i-1]; marker=started(side,phase,i)
    req(not marker.exists(),'attempted slot never repeated')
    n=path.stem; b=m.raw(q); original=m.raw('Q5')
    req(original[0]['value']==.11,'mask exposure not original')
    before=labels(n+'-before')
    req(all(v['value']==20 for v in before),'baseline must be exact Size 20')
    vis=observations(side,n,'before')
    req(match(vis,pane_receipt(side,'revealed')),'not the full approved visible setup')
    check=m.runner.run(qe.BIN,'--preflight')
    req(m.runner.ok(check) and 'preflight passed. No input sent.' in check['stdout'],'hidden binary preflight failed')
    r=dict(id=c,side=side,phase=phase,index=i,protocol=qe.PROTOCOL,status='blocked',before=b,beforeUI=before,
        preflight=check,env=env,layout='b',route=json.loads((inp/'routes'/f'{c}-{side}.json').read_bytes()))
    try:
        wheel(-1,-1)
        p=observations(side,n,'hidden')
        r['hiddenPaneSHA']=m.runner.sha(p)
        req(match(p,pane_receipt(side,'hidden')) and m.raw(q)==b and m.raw('Q5')==original,
            'hidden pane differs from exact reviewed reference')
        m.guard(side,env)
        with marker.open('x') as x:x.write(time.strftime('%FT%TZ',time.gmtime()))
        outcome=m.runner.run(qe.BIN,'--armed',inp/'routes'/f'{c}-{side}.json',q)
        ev=json.loads(outcome['stdout'] or '[]'); r.update(runnerExit=outcome['code'],runnerMessage=outcome['stderr'],events=ev)
        a=r['after']=m.raw(q)
        req(a==b and m.raw('Q5')==original,'protected values changed')
        if side=='FT' or not m.runner.ok(outcome):
            m.guard(side,env);wheel(50)
            req(m.raw(q)==a and m.raw('Q5')==original,'readback reveal changed fixture')
        aa=r['afterUI']=labels(n+'-after')
        af=observations(side,n,'after')
        r['afterPaneSHA']=m.runner.sha(af)
        if aa[0]['value']!=20:
            req(any(x['action'] in ('partial','arrive') for x in ev),'no input trace to justify a reset')
            r['resetAction']=m.edit(side,q,'20')
        m.guard(side,env);wheel(50)
        r['reset']=m.raw(q);r['resetUI']=labels(n+'-reset')
        p=observations(side,n,'reset')
        req(r['reset']==b and m.raw('Q5')==original and r['resetUI'][0]['value']==20
            and match(p,pane_receipt(side,'revealed')),'trusted baseline not restored')
        m.guard(side,env);req(m.runner.ok(outcome),'input runner refusal, no retry')
        t=ev[-1]['seconds'];qe.evidence(dict(r,seconds=t))
        r['status']='miss';r['targetUI']=aa[0]['value']==35
        rates=[x['distance']/x['elapsed'] for x in ev if x['action']=='arrive']
        r.update(strictRaw=True,displayRawInBand=True,segments=rates,pathPace=qe.pace(ev))
        req(all(176.4<=a<=183.6 for a in rates+[r['pathPace']]),'speed outside ±2%')
        req(r['targetUI'],'target size missed')
        r.update(status='hit',seconds=t)
    except Exception as e:
        r['error']=str(e)
        if r['status']=='blocked':raise
    finally:
        m.runner.output(path,r);print(n,r['status'],r.get('error',''),flush=True)
def score():
    a,b=counts('formal').values()
    pairs=[(l['seconds'],f['seconds']) for l,f in zip(a,b) if l.get('status')==f.get('status')=='hit' and l['before']==f['before']]
    cal=[sum(v.get('status')=='hit' for v in l) for l in counts('cal').values()]
    w=csv.writer(sys.stdout);w.writerow(['case','LR cal','FT cal','LR formal','FT formal','valid screen pairs','valid strict pairs','basis','LR s','FT s','LR - FT','less %','LR / FT'])
    stat=['']*5
    if len(pairs)>=8 and all(a) and all(b) and min(cal)>=2:
        l,f=map(statistics.median,zip(*pairs));stat=[l,f,l-f,100*(l-f)/l,l/f]
    w.writerow([c,*cal,sum(map(bool,a)),sum(map(bool,b)),len(pairs),len(pairs),'tool size',*stat])
args=sys.argv[1:]
if args==['freeze']:freeze()
elif args==['score']:score()
elif args==['selftest']:
    a=crop(pane_receipt('LR','revealed')); i=next(i for i,v in enumerate(a) if v<253 and a[i-1]!=v)
    assert fullmatch(a,a[:i]+bytes([a[i]+1])+a[i+1:]); assert not fullmatch(a,a[:i]+bytes([a[i]+2])+a[i+1:]); assert not fullmatch(a,a[1:]+a[:1]); assert not fullmatch(a,a[:-1]); print('same-size ±1 accepts; ±2, one-pixel shift and short crop refuse')
elif len(args)==2 and args[0] in sides and args[1] in ('cal','formal'):
    s,phase=args
    with (night/'dot/batch-operator.lock').open('a') as batch,(night/'dot/live-operator.lock').open('a') as live:
        for fd in (batch,live):fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        for i,p in enumerate(records(s,phase),1):
            req(not p.exists(),'previous slot: never repeat')
            if phase=='formal' and lost()>=3:print('Not started:',i,'three lost pairs');break
            if phase=='formal' and s=='FT':req(records('LR',phase)[i-1].is_file(),'matching native slot absent')
            one(s,phase,i)
else:raise SystemExit('use freeze / score / LR|FT cal|formal')
