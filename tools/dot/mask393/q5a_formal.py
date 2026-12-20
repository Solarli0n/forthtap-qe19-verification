"""One fixed formal side block. The independent GO states the frozen side order."""
from pathlib import Path
import fcntl,subprocess as sp,sys
import slots as m
s,order=sys.argv[1:]
C='Q5a'
decision=m.night/'codex/Q5a393-FORMAL-GO.md'
d=decision.read_text()
m.req(s in m.SIDES and d.startswith('GO Q5a393-formal QE19-2155') and order in ('FT-LR','LR-FT')
      and order in d,'use order frozen by independent review')
first,second=order.split('-')
m.req(all(sum(m.get(p).get('status')=='hit' for p in m.matrix(C,k,'cal'))>=2
          and all(p.is_file() for p in m.matrix(C,k,'cal')) for k in m.SIDES),'calibration incomplete')
with (m.night/'dot/batch-operator.lock').open('a') as lock:
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    own=m.matrix(C,s,'formal')
    m.req(not any(p.exists() or p.with_suffix('.started').exists() for p in own),'This block already has an attempted slot; do not rerun.')
    if s==second:m.req(m.matrix(C,first,'formal')[0].is_file(),'first side not started')
    setup=[sys.executable,'-B',Path(__file__).with_name('set_baseline.py'),s,'formal']
    sp.run([*setup,'zero'],check=True,timeout=140)
    try:
        for i in range(1,11):
            losses=sum(any(m.get(f).get('status') in ('miss','blocked') for f in pair) for pair in zip(
                m.matrix(C,'LR','formal'),m.matrix(C,'FT','formal')))
            if losses>=3:print('Not started:',i,'three lost pairs');break
            if s==second:m.req(m.matrix(C,first,'formal')[i-1].is_file(),'matching first-side slot absent')
            sp.run([sys.executable,'-B',Path(__file__).with_name('slots.py'),'slot',C,s,'formal',str(i)],check=True,timeout=140)
    finally:
        sp.run([*setup,'restore'],check=True,timeout=140)
