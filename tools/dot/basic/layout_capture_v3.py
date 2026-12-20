"""Benchmark layout evidence only; read-only ROI after QEInput preflight, no mouse or key input."""
from pathlib import Path
import hashlib, json, os, subprocess as sp, sys, tempfile, time
base=Path(__file__).resolve().parent
night=base.parents[1]
out=Path(sys.argv[1]).resolve();case,side,phase,idx=sys.argv[2:]
if out.parent!=night/'runs' or case not in ('Q1a','Q2a','Q3a','Q1b','Q2b','Q3b') or side not in ('FT','LR') or phase not in ('cal','formal') or not 1<=int(idx)<=(3 if phase=='cal' else 10):
    raise SystemExit('invalid destination or case')
binary=night/'codex/input180/dist/QEInput'
name=f'{phase}-{case}-{side}-{int(idx):02}-layout'
ev=out/(name+'.png');meta=out/(name+'.json')
if ev.exists() or meta.exists():raise SystemExit('layout evidence already exists')
protocol=json.loads((out/'protocol.json').read_text())
if hashlib.sha256(binary.read_bytes()).hexdigest()!=protocol['hashes'][str(binary)]:raise SystemExit('binary identity')
pre=sp.run([binary,'--preflight'],check=True,capture_output=True,text=True,timeout=12).stdout
if 'preflight passed. No input sent.' not in pre or 'expectedTitleMatches=1' not in pre or 'focusMatches=true same=true' not in pre:
    raise SystemExit('unproven exact foreground')
with tempfile.TemporaryDirectory(prefix='roi-',dir=out) as d:
    f=Path(d)/'roi.png'
    sp.run(['/usr/sbin/screencapture','-x','-R887,222,361,128','-t','png',str(f)],check=True,timeout=6)
    ff='/opt/homebrew/bin/ffmpeg'
    probe=sp.check_output(['/usr/bin/sips','-g','pixelWidth','-g','pixelHeight',f],text=True,timeout=5)
    if 'pixelWidth: 722' not in probe or 'pixelHeight: 256' not in probe:raise SystemExit('Wrong pixel dimensions')
    sp.run([ff,'-v','error','-n','-i',f,'-vf','crop=720:255:1:1:exact=1,format=rgb24','-frames:v','1',ev],check=True,timeout=8)
def raw(p):
    fmt='format=rgb24,crop=720:255:1775:445:exact=1' if p.suffix=='.jpg' else 'format=rgb24'
    data=sp.check_output([ff,'-v','error','-i',p,'-vf',fmt,'-frames:v','1','-f','rawvideo','-'],timeout=8)
    if len(data)!=720*255*3:raise SystemExit('wrong screenshot geometry')
    return data
def distance(a,b):
    return sum(abs(x-y) for x,y in zip(a,b))/len(a)
a,b,c=map(raw,(ev,base/'basic-visible-current.jpg',base/'basic-hidden-current.jpg'))
d,e,f=distance(a,b),distance(a,c),distance(b,c)
dist=(d,e,f)
if f<3 or min(d,e)>f*.32 or abs(d-e)<f*.4:raise SystemExit(f'Ambiguous Basic layout: {dist}')
value='visible' if d<e else 'hidden'
if value!=('visible' if case.endswith('a') else 'hidden'):raise SystemExit(f'wrong Basic layout: {value} {dist}')
pre2=sp.run([binary,'--preflight'],check=True,capture_output=True,text=True,timeout=12).stdout
if 'preflight passed. No input sent.' not in pre2:raise SystemExit('unproven exact foreground after screenshot')
with meta.open('x') as jsonfile:
    json.dump(dict(case=case,side=side,phase=phase,index=int(idx),visible=value=='visible',epoch=time.time(),
                   method='existing Basic ROI classifier; exact foreground checks before and after the region capture',
                   evidence=ev.name,sha256=hashlib.sha256(ev.read_bytes()).hexdigest(),distances=dist,
                   ref_hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (base/'basic-visible-current.jpg',base/'basic-hidden-current.jpg')}),jsonfile)
print(name,value,dist,flush=True)
