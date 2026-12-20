import sys
import slots
s=sys.argv[1]
approval=slots.night/'codex/Q6a-FORMAL-GO.md'
slots.req(s in slots.SIDES and approval.read_text().startswith('GO Q6a-formal QE19-2155'),'formal gate')
slots.state();slots.guard(s);b=slots.raw('Q6');r=slots.ui('Q6',f'q6a-formal-{s}-prep-before')
slots.req(r[0]['value']==2.7 and slots.raw('Q5')[0]['value']==.11,'original size and mask')
e=slots.edit(s,'Q6','20')
a=slots.ui('Q6',f'q6a-formal-{s}-prep-after')
slots.req(a[0]['value']==20 and slots.raw('Q6')==b,'unstable formal baseline')
slots.runner.output(slots.out/f'q6a-formal-{s}-prep.json',dict(before=b,sizeBefore=r,sizeAfter=a,change=e))
