"""Generate compile-time constants, never loaded as runtime permissions."""
from pathlib import Path
import json
base=Path(__file__).resolve().parent
def opt(q):return 'nil' if q is None else str(q)
rows=[]
for f in sorted((base/'routes').glob('*.json')):
 r=json.loads(f.read_text())
 q=f.stem[:2]
 assert q in ('Q1','Q2','Q3','Q5','Q6')
 args=', '.join(name+': '+opt(r.get(name)) for name in ('center','start','end','key','reveal','scroll','crop'))
 rows.append('    ("'+q+'", Route('+args+')), // '+f.stem)
assert len(rows)==20
(base/'Sources/Routes.swift').write_text('// Frozen, layout must be independently verified by the operator.\nlet permittedRoutes: [(String,Route)] = [\n'+'\n'.join(rows)+'\n]\n')
