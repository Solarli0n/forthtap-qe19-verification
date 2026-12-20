"""One exact Q6b block plus guaranteed guarded attempt at restoration."""
from pathlib import Path
import subprocess as sp,sys,time
h=Path(__file__).resolve().parent
sys.path.insert(0,str(h.parent/'mask'))
import slots as m
s,phase=sys.argv[1:]; out=m.night/'runs/hidden-micro-468-180-v1'; q='Q6'
def need(x,message):m.req(x,message)
need(s in m.SIDES and phase in ('cal','formal'),'args')
gate=m.night/'codex'/('Q6b-CAL-GO.md' if phase=='cal' else 'Q6b-FORMAL-GO.md')
need(gate.is_file() and gate.read_text().startswith(f'GO Q6b-{phase} QE19-2155'),'phase approval missing')
root=f'Q6b-{phase}-{s}'
need(not (out/f'{root}-prep.json').exists(),'do not repeat block')
m.state();m.guard(s);m.bound(q)
def wheel():
    r=m.runner.run(m.here/'scroll-positioned/MaskScroll',50);need(m.runner.ok(r),'top scroll failed')
def siz(tag,expected):
    a=[m.layout.read(q,out/f'{root}-{tag}-{i}') for i in (1,2)]
    need(all(v['value']==expected and v['detected_y']==252 for v in a),'unexpected size or position');return a
before=m.raw(q); original=m.raw('Q5');need(original[0]['value']==.11,'mask exposure not original')
wheel(); orig=siz('original',2.7)
setup=m.edit(s,q,'20')
try:
    wheel()
    v=siz('before',20)
    need(m.raw(q)==before and m.raw('Q5')==original,'prep changed protected state')
    m.runner.output(out/f'{root}-prep.json',dict(before=before,original=orig,baseline=v,setup=setup))
    sp.run([sys.executable,'-B',h/'q6b_micro.py',s,phase],check=True,timeout=1400)
finally:
    m.guard(s);wheel()
    need(m.raw(q)==before and m.raw('Q5')==original,'protected change, stop without writes')
    v=[m.layout.read(q,out/f'{root}-pre-restore-{i}') for i in (1,2)]
    need(v[0]['value']==v[1]['value'] and all(z['detected_y']==252 for z in v)
        and v[0]['value'] in (2.7,20.,35.),'unrecognised brush state; no write')
    if v[0]['value']!=2.7:
        r=m.runner.run(m.here/'restore-size/RestoreInitialBrush','Q6','2,7')
        need(m.runner.ok(r),'original-size restoration refused')
        time.sleep(.65)
    a=siz('restored',2.7)
    need(m.raw(q)==before and m.raw('Q5')==original,'restore changed fixture')
    m.runner.output(out/f'{root}-restored.json',dict(before=before,mask=original,originalSize=a))
    print('Original Size 2.7, mask .11 and Develop confirmed after block')
