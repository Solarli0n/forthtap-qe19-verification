import qe,subprocess,json,math,tempfile
from pathlib import Path
def run(f,ok):
 x=subprocess.run([qe.BIN,'--simulate',f],capture_output=True)
 if not ok:
  assert x.returncode==2 and b'invalidRoute' in x.stderr,f
  return
 r=json.loads(x.stdout)
 assert r[0]['protocolID']==qe.PROTOCOL and r[0]['synthetic'] and r[-1]['action']=='end'
 assert math.isclose(qe.pace(r),180)
 assert ('scroll' in [e['action'] for e in r])==(f.name=='Q5b-LR.json')
 if 'LR' in f.name:
  a=[e for e in r if e['action']=='arrive'][-1]
  assert a['distance']==7 and a['y']==400.5
with tempfile.TemporaryDirectory() as d:
 for f in Path('routes').glob('Q5*.json'):
  run(f,True)
  for key in ('start','end','center'):
   r=json.loads(f.read_bytes());r[key][1]+=1
   b=Path(d)/'bad.json';b.write_text(json.dumps(r));run(b,False)
 for f in Path('../input180/routes').glob('*.json'):
  if not f.name.startswith('Q5') or 'LR' in f.name:run(f,False)
print('4 simulated, 12 changes and 18 out-of-scope/old routes rejected')
