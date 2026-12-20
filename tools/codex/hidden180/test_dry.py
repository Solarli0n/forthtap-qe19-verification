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
 route=json.loads(f.read_text())
 lr='LR' in f.name
 assert [e['action'] for e in r if e['action'] in ('scroll','arrive')]==(['arrive','scroll','arrive','arrive'] if lr else ['arrive'])
 assert [[e['x'],e['y']] for e in r if e['action']=='arrive']==([[1244,410],route['start']] if lr else [])+[route['end']]
with tempfile.TemporaryDirectory() as d:
 for f in Path('routes').glob('*.json'):
  run(f,True)
  for key in json.loads(f.read_text()):
   r=json.loads(f.read_bytes())
   if isinstance(r[key],list):r[key][1]+=1
   else:r[key]+=1
   b=Path(d)/'bad.json';b.write_text(json.dumps(r));run(b,False)
 for f in Path('../input180/routes').glob('*.json'):
  if f.name not in ('Q5a-FT.json','Q6a-FT.json') and not (Path('routes')/f.name).exists():run(f,False)
print('4 simulated, 16 changes and 14 out-of-scope routes rejected')
