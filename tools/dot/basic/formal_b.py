"""Preserve numbered evidence. Continue only on normal misses; real guard failures stop."""
from pathlib import Path
import fcntl, json, os, subprocess as sp, sys
d=Path(__file__).resolve().parent
night=d.parent.parent
out=(night/'runs/basic-468-180-v1')
side=sys.argv[1]
if side not in ('LR','FT') or 'Formal Q1b, Q2b, Q3b approved' not in (night/'codex/REPLY-05.md').read_text():
    raise SystemExit('wrong side or missing approval')
def path(c,s,n):return out/f'formal-{c}-{s}-{n:02}.json'
def failures(c):
    return sum(any(p.is_file() and json.loads(p.read_bytes()).get('status')!='hit'
        for p in (path(c,'FT',i),path(c,'LR',i))) for i in range(1,11))
with (night/'dot/batch-operator.lock').open('a') as lock:
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    for i in range(1,11):
        for c in ('Q1b','Q2b','Q3b'):
            p=path(c,side,i)
            if p.exists():
                if json.loads(p.read_bytes()).get('status') not in ('hit','miss'):
                    raise SystemExit(f'Safety-blocked prior slot: {p.name}; no automatic resume')
                continue
            if p.with_suffix('.started').exists():raise SystemExit(f'Unresolved started slot {p.name}; no restart')
            if failures(c)>=3:
                print(c,'not started; three lost pairs already recorded',i,flush=True)
                continue
            if side=='FT' and not path(c,'LR',i).exists():raise SystemExit(f'Missing matching LR slot {c} {i}')
            if side=='LR' and (c,i)!=('Q1b',1):
                sp.run([sys.executable,'-B',d/'prepare_hidden.py',c,side,'formal',str(i)],check=True,timeout=48)
            else:
                sp.run([sys.executable,'-B',d/'layout_capture_v3.py',out,c,side,'formal',str(i)],check=True,timeout=40)
            sp.run([sys.executable,'-B',d/'run.py','slot',out,'--case',c,'--side',side,'--phase','formal','--index',str(i)],check=True,timeout=150)
