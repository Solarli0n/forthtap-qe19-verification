"""Restoration only: prior size 2.7 verified before first brush block."""
from pathlib import Path
import sys,json,time,subprocess as sp
import slots
q='Q6';side,tag=sys.argv[1:]
out=slots.out
if side not in ('LR','FT') or tag not in ('FT-cal','LR-formal','FT-formal'):raise SystemExit('bad restoration slot')
slots.guard(side)
b=slots.raw(q)
ui=slots.ui(q,tag+'-restore-original-size-before')
slots.req(ui[0]['value'] in (20.,2.7),'unexpected working size, no auto change')
if ui[0]['value']==20:
    act=slots.runner.run(slots.here/'restore-size/RestoreInitialBrush','Q6','2,7')
    slots.req(slots.runner.ok(act),'size restore refused')
    time.sleep(.65)
slots.guard(side)
rz=slots.raw(q); visuals=slots.ui(q,tag+'-restore-original-size-after')
slots.req(rz==b and visuals[0]['value']==2.7 and slots.raw('Q5')[0]['value']==.11,'restoration unproven')
slots.runner.output(out/f'{tag}-original-size-restored.json',dict(before=b,after=rz,originalSize=visuals))
print(tag,'original 2.7 restored twice; Develop protected')
