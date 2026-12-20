"""One diagnostic +.44 per side; entirely untimed, separate from the benchmark slots."""
from pathlib import Path
import json,sys,subprocess as sp,time,fcntl
import layout
night=layout.NIGHT
out=night/'runs/mask-468-180-v1'
sys.path[:0]=[str(night/'dot/basic'),str(night/'codex/input180')]
import run as runner
import qe
side=sys.argv[1]
req=layout.req
req(side=='FT' and 'одобряю отдельную проверку единиц +0,44' in (night/'codex/REPLY-06.md').read_text(),'missing grant')
basic=out.parent/'basic-468-180-v1'
protocol=json.loads((basic/'protocol.json').read_bytes())
prefix=f'scale-{side}'
prot='c8d4d1b9a8a5a918416492308f06fdc57f9fb434904359c535071491cd5b3010'
def safe():
    layout.warm()
    sp.run([basic/'CheckNeutral'],check=True,capture_output=True,timeout=10)
    p=[x for x in sp.check_output(['/bin/ps','-ax','-o','comm='],text=True).splitlines() if x.endswith('/Contents/MacOS/ForthTap')]
    proof='Version: 0.9.468.1 Status: This plug-in is enabled.' if side=='FT' else 'Version: 0.9.461.1 Status: This plug-in is currently disabled.'
    pp=[out/'FT-scale-enabled.ax.txt'] if side=='FT' else [out/f'LR-disabled-{n}.ax.txt' for n in (1,2)]
    req(all(a.is_file() and 0<=time.time()-a.stat().st_mtime<1800 and str(runner.MODULE) in a.read_text() and proof in a.read_text() for a in pp),'unproven plugin state')
    if side=='LR':req(not p and runner.tree(runner.MODULE)==protocol['stockModule'],'native pair')
    else:req(p==[str(runner.APP/'Contents/MacOS/ForthTap')] and runner.tree(runner.MODULE)==protocol['candidateModule'],'test pair')
def read(stage):
    d=[]
    for i in (1,2):
        a=qe.snapshot('Q5')
        req(a['photo']==9 and a['protected']==prot,'wrong mask or protected state')
        p=out/f'{prefix}-{stage}-{i}'
        cue=layout.y_label('Q5',p.with_suffix('.label.png'))
        req(cue['confidence']>=.90 and abs(cue['detected_y']-273)<1.01,'Exposure label not at prospectively documented position '+str(cue))
        png=p.with_suffix('.field.png')
        layout.capture(png,1180,269,68,23)
        value=layout.run(layout.D/'scale-ft-observed/ScaleFTField','Q5').decode().strip()
        ui=float(value.replace(',','.'))
        req(ui in (0.,.44),'not expected diagnostic scale value')
        cue.update(display=value,value=ui,number_image=png.name,number_sha256=layout.hashlib.sha256(png.read_bytes()).hexdigest())
        d.append({'raw':a,'ui':cue})
    req(d[0]['raw']==d[1]['raw'] and d[0]['ui']['value']==d[1]['ui']['value'],'unstable double reading')
    return d
def enter(t):
    safe()
    a=sp.run([layout.D/'scale-ft-observed/ScaleFTField','Q5',t],capture_output=True,text=True,timeout=14)
    req(a.returncode==0,a.stderr+' '+a.stdout)
    safe()
    return a.stdout.strip()
def same(rows,raw,ui):return all(x['raw']['value']==raw and x['ui']['value']==ui for x in rows)
def do():
    state={}
    safe()
    for x in ('observer-tools.sha256','layout-source.sha256','scale-plan.sha256','scale-ft-observed.sha256'):
        sp.run(['/usr/bin/shasum','-c',out/x],cwd=night,check=True,stdout=sp.DEVNULL)
    req(not list(out.glob(prefix+'-*')),'per-side diagnostic already started')
    with (out/f'{prefix}-started').open('x') as f:f.write(time.strftime('%FT%TZ',time.gmtime()))
    try:
        initial=state['initial']=read('initial')
        if side=='LR':
            req(same(initial,.11,.44),'original mask not matched')
            state['initial_zero_setup']=enter('0')
        else: req(same(initial,0.,0.),'await exact zero baseline')
        b=state['before']=read('before');req(same(b,0.,0.),'zero not proved')
        state['set']=enter('0,44')
        v=state['after']=read('after')
        state['eligible']=all(x['ui']['value']==.44 and abs(4*x['raw']['value']-.44)<.005 for x in v)
        state['return']=enter('0')
        w=state['reset']=read('reset');req(same(w,0.,0.),'reset failed')
        print(prefix,'scale eligible',state['eligible'],'UI',v[0]['ui']['value'],'raw',v[0]['raw']['value'],'reset exact',flush=True)
    finally:
        with (out/f'{prefix}.json').open('x') as f:json.dump(state,f,indent=2,ensure_ascii=False)
with (night/'dot/live-operator.lock').open('a') as lock:
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);do()
