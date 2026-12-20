"""One fixed Q5a Y382 block, accepting neither Y393 nor data from a different profile."""
from pathlib import Path
import fcntl,subprocess as sp,sys
import slots as m
s,phase=sys.argv[1:]
C='Q5a'
r=m.night/'runs/hidden-468-180-v1'
m.req(s in m.SIDES and phase in ('cal','formal'),'args')
gate=m.night/'codex/REPLY-11.md'
m.req('Y382 у ОБЕИХ' in gate.read_text() and all((r/f'{side}-probe.json').is_file() for side in m.SIDES),'both validated layouts required')
for side in m.SIDES:
    g=m.get(r/f'{side}-probe.json')
    m.req([x['detected_y'] for x in g['Q5aVisible']+g['Q5aVisibleRepeat']]==[382]*4,'layout evidence wrong')
if phase=='formal':
    decision=m.night/'codex/Q5a382-FORMAL-GO.md'
    m.req(decision.is_file() and decision.read_text().startswith('GO Q5a382-formal QE19-2155'),'formal authorization')
with (m.night/'dot/batch-operator.lock').open('a') as lock:
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    n=3 if phase=='cal' else 10
    m.req(not any(p.exists() or p.with_suffix('.started').exists() for p in m.matrix(C,s,phase)),'This block has an attempted slot; do not rerun')
    m.bound('Q5');m.state();m.guard(s)
    root=f'Q5a382-{phase}-{s}'
    original=m.raw('Q5');full=m.raw('Q6');u=m.ui('Q5',root+'-original')
    m.req(original[0]['value']==.11 and all(a['value']==.44 and a['detected_y']==382 for a in u),'not compatible initial state')
    r0=m.edit(s,'Q5','0');b=m.raw('Q5');v=m.ui('Q5',root+'-baseline')
    m.req(b[0]['value']==0 and all(a['value']==0 and a['detected_y']==382 for a in v),'preparation not exact')
    m.runner.output(m.out/(root+'-baseline.json'),dict(before=original,originalUI=u,after=b,baselineUI=v,action=r0))
    try:
        for i in range(1,n+1):
            if phase=='formal':
                pairs=zip(*(m.matrix(C,k,phase) for k in m.SIDES))
                losses=sum(any(m.get(f).get('status') in ('miss','blocked') for f in pair) for pair in pairs)
                if losses>=3:print('Not started:',i,'three lost pairs');continue
                if s=='FT':m.req((m.out/f'formal-{C}-LR-{i:02}.json').exists(),'missing native partner')
            sp.run([sys.executable,'-B',Path(__file__).with_name('slots.py'),'slot',C,s,phase,str(i)],check=True,timeout=140)
    finally:
        r1=m.raw('Q5');u1=m.ui('Q5',root+'-pre-restore')
        m.req(r1==b and all(a['value']==0 and a['detected_y']==382 for a in u1),'cannot restore without exact zero')
        out=m.edit(s,'Q5','0,44');r2=m.raw('Q5');u2=m.ui('Q5',root+'-restored')
        m.req(r2==original and all(a['value']==.44 and a['detected_y']==382 for a in u2) and m.raw('Q6')==full,'restoration unproven')
        m.runner.output(m.out/(root+'-restored.json'),dict(reset=out,ui=u2,original=r2))
        print('Original .44 / .11 confirmed twice; full Develop restored.')
