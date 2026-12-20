from pathlib import Path
import json,sys,subprocess as sp
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'codex/input180'))
import layout,qe
out=layout.NIGHT/'runs/mask-468-180-v1'
r=layout.D/'restore-exposure/RestoreExposure'
b=layout.NIGHT/'runs/basic-468-180-v1/CheckNeutral'
p='c8d4d1b9a8a5a918416492308f06fdc57f9fb434904359c535071491cd5b3010'
def require(x,m):
    if not x:raise RuntimeError(m)
def check(stage,expected):
    a=qe.snapshot('Q5')
    require(a==qe.snapshot('Q5') and a['photo']==9 and a['protected']==p and a['value']==expected,'mask identity')
    readings=[]
    for i in [1,2]:
        shape=layout.y_label('Q5',out/f'{stage}-label-{i}.png')
        require(shape['confidence']>.9 and abs(shape['detected_y']-366)<1,'field position uncertain')
        png=out/f'{stage}-numeric-{i}.png';layout.capture(png,1180,362,68,24)
        v=float(layout.run(r,'Q5').decode().strip().replace(',','.'))
        require(abs(v-expected*4)<.00001,'UI mismatch')
        readings.append({'raw':a,'ui':v,'label':shape,'capture':png.name})
    return readings
def run():
    layout.warm();sp.run([b],check=True)
    bt=check('original-mask-before',0.)
    sp.run([r,'Q5','0,44'],check=True)
    sp.run([b],check=True);layout.warm()
    at=check('original-mask-after',.11)
    with (out/'original-mask-restored.json').open('x') as f:json.dump({'before':bt,'restored':at},f,indent=2)
    print('Original UI +0.44, raw 0.11, same protected snapshot twice')
run()
