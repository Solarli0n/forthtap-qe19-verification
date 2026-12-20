from pathlib import Path
import fcntl,sys,subprocess as sp,json
import slots
side=sys.argv[1]
approval=slots.night/'codex/Q6a-FORMAL-GO.md'
slots.req(side in ('LR','FT') and approval.is_file() and approval.read_text().startswith('GO Q6a-formal QE19-2155'),'formal independent calibration approval required')
with (slots.night/'dot/batch-operator.lock').open('a') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 for i in range(1,11):
  p=slots.out/f'formal-Q6a-{side}-{i:02}.json'
  if p.exists():
   if slots.get(p).get('status') not in ('hit','miss'):raise SystemExit(f'prior blocked {p.name}')
   continue
  if p.with_suffix('.started').exists():raise SystemExit('unresolved attempted slot')
  losses=sum(any(slots.get(f).get('status') in ('miss','blocked') for f in (l,r)) for l,r in zip(slots.matrix('Q6a','LR','formal'),slots.matrix('Q6a','FT','formal')))
  if losses>=3:print('Not started:',i,'three lost pairs');continue
  if side=='FT' and not (slots.out/f'formal-Q6a-LR-{i:02}.json').exists():raise SystemExit('missing native pair')
  sp.run([sys.executable,'-B',Path(__file__).with_name('slots.py'),'slot','Q6a',side,'formal',str(i)],check=True,timeout=140)
