from pathlib import Path
import tempfile,subprocess,json,sys,math
from qe import pace,PROTOCOL
base=Path(__file__).resolve().parent
binary=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else base/'dist/QEInput'
rs=sorted((base/'routes').glob('*.json'))
assert len(rs)==20
with tempfile.TemporaryDirectory() as tmp:
    bad=Path(tmp)/'wrong.json'
    for f in rs:
        run=subprocess.run([binary,'--simulate',f],capture_output=True)
        assert not run.returncode,(f.name,run.stderr)
        ev=json.loads(run.stdout)
        assert ev[0]['synthetic'] and ev[0]['protocolID']==PROTOCOL and ev[-1]['action']=='end'
        assert math.isclose(pace(ev),180)
        a=[e['action'] for e in ev]
        assert ('scroll' in a)==(f.stem in ('Q5b-LR','Q6b-LR'))
        assert a.count('press')== (0 if f.stem.endswith('FT') else 1+int(f.stem in ('Q1b-LR','Q2b-LR','Q3b-LR')))
        for prop in ['end','center','crop','extra']:
            route=json.loads(f.read_text())
            if prop in ('end','center'): route[prop][1]+=1
            else:route[prop]=True
            bad.write_text(json.dumps(route))
            result=subprocess.run([binary,'--simulate',bad],capture_output=True)
            assert result.returncode==2 and b'invalidRoute' in result.stderr,(f.name,prop,result.stderr)
    print('20 valid dry routes at 180 pt/s, 80 malformed routes rejected. No input posted.')
