"""Non-interactive verifier for the target label, field settings and scale evidence."""
import hashlib, json, math, re, subprocess as s, tempfile, time
from pathlib import Path
D=Path(__file__).resolve().parent
NIGHT=D.parent.parent
BIN=NIGHT/'codex/mask393/dist/QEInput'
FF='/opt/homebrew/bin/ffmpeg'
REFSIZE=(772,830)
LABEL={'Q5':(911,393,46,16),'Q6':(937,252,31,16)}
def req(x,m):
    if not x:raise RuntimeError(m)
def run(*a,timeout=12):return s.check_output(list(map(str,a)),stderr=s.PIPE,timeout=timeout)
def warm():
    r=run(BIN,'--preflight').decode()
    req('preflight passed. No input sent.' in r and 'expectedTitleMatches=1' in r and 'focusMatches=true same=true' in r,'exact guarded Lightroom not in front')
def gray(p,crop=None):
    f=['-vf',f'format=gray,crop={crop}:exact=1'] if crop else ['-vf','format=gray']
    return run(FF,'-v','error','-i',p,*f,'-frames:v','1','-f','rawvideo','-')
def capture(p,x,y,w,h):
    req(not p.exists(),'evidence exists')
    warm()
    run('/usr/sbin/screencapture','-x',f'-R{x},{y},{w},{h}','-t','png',p)
    warm()
def y_label(q,p):
    x,y,w,h=LABEL[q]
    sy=209;ey=493
    ww,hh=w*2,h*2
    capture(p,x,sy,w,ey-sy)
    src=gray(p)
    ref=gray(D/f'Ref-{q}.png',f'{ww}:{hh}:{2*(x-885)}:{2*((382 if q=="Q5" else y)-122)}')
    req(len(src)==ww*(ey-sy)*2 and len(ref)==ww*hh,'screen dimensions differ')
    mean=sum(ref)/len(ref); ref=[x-mean for x in ref]
    nr=math.sqrt(sum(x*x for x in ref)); req(nr>0,'empty reference')
    best=(-2.,-1)
    for k in range(0,(ey-sy)*2-hh+1):
        a=src[k*ww:(k+hh)*ww]
        u=sum(a);v=sum(x*x for x in a)-u*u/len(a)
        if v>1:
            val=sum(x*y for x,y in zip(a,ref))/(nr*math.sqrt(v))
            best=max(best,(val,k))
    return {'confidence':best[0],'detected_y':sy+best[1]/2,'nominal_y':y,'evidence':str(p.name),
            'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
def read(q,prefix):
    p=prefix.with_suffix('.label.png')
    result=y_label(q,p)
    req(result['confidence']>=.82 and abs(result['detected_y']-result['nominal_y'])<3,'target label not at expected coordinate '+repr(result))
    fpos={'Q5':(1180,389,68,23),'Q6':(1180,248,68,23)}[q]
    cap=prefix.with_suffix('.field.png')
    capture(cap,*fpos)
    raw=run(D/'MaskField',q).decode().strip()
    req(re.fullmatch(r'[+−-]?[0-9]+(?:[,.][0-9]+)?',raw),'not numeric field')
    v=float(raw.replace(',','.').replace('−','-'))
    result.update(display=raw,value=v,number_image=cap.name,number_sha256=hashlib.sha256(cap.read_bytes()).hexdigest())
    return result
if __name__=='__main__':
    import sys
    p=Path(sys.argv[2]).resolve()
    req(p.parent==NIGHT/'runs/mask393-468-180-v1','wrong evidence directory')
    print(json.dumps(read(sys.argv[1],p),ensure_ascii=False))
