"""One untimed confirmed preparation or restoration, no measured input."""
import sys
import slots
s,p,action=sys.argv[1:]
if s not in slots.SIDES or p not in ('cal','formal') or action not in ('zero','restore'):raise SystemExit('bad prep operation')
slots.state();slots.bound('Q5');slots.guard(s)
root=f'{s}-{p}-{action}'
b=slots.raw('Q5');ui=slots.ui('Q5',root+'-before')
v0,v1=(.11,0.) if action=='zero' else (0.,.11)
slots.req(b[0]['value']==v0 and abs(ui[0]['value']-4*v0)<1e-8,'unexpected mask starting state')
slots.req(all(x['detected_y']==393 for x in ui),'unexpected geometry')
cmd=slots.edit(s,'Q5','0' if action=='zero' else '0,44')
c=slots.raw('Q5');af=slots.ui('Q5',root+'-after')
slots.req(c[0]['value']==v1 and abs(af[0]['value']-4*v1)<1e-8 and all(x['detected_y']==393 for x in af),'restore or prep mismatch')
slots.runner.output(slots.out/f'{root}.json',dict(before=b,uiBefore=ui,after=c,uiAfter=af,command=cmd))
print(root,'exact protected baseline',c[0]['value'])
