# -*- coding: utf-8 -*-
import json
from study import base
routes=json.loads((base/'rotation.json').read_text())
assert len(routes)==5 and len({r['cropState'] for r in routes})==1
assert [r['pair'] for r in routes]==[1,1,1,2,2]
for r in routes:
    seq=r['events']
    assert r['photo']=='Bulk-001' and r['start']==0 and -5.2<=r['angle']<=-4.8
    assert seq[0][0]=='keyDown' and seq[-1][0]=='keyUp' and (seq[-1][1]-seq[0][1])/1000==r['seconds']
    assert sum(a=='click' for a,_ in seq)==int(r['route']!='Quick Edit')
ft,lr,slider,ft2,lr2=routes
assert [r['route'] for r in routes]==['Quick Edit','Crop corner','Angle slider','Quick Edit','Crop corner']
assert lr['seconds']<slider['seconds']
x,y=[[r['seconds'] for r in routes if r['route']==k] for k in ['Quick Edit','Crop corner']]
a,b=[sum(round(seconds*1000) for seconds in side)/2000 for side in (x,y)]
result=[a,b,b-a,100*(b-a)/b,min(x),max(x),min(y),max(y)]
if __name__=='__main__':print('Q4a',result[:4])
