"""Benchmark layout evidence only; read-only ROI after QEInput preflight, no mouse or key input."""
from pathlib import Path
from PIL import Image
import hashlib, json, os, subprocess as sp, sys, tempfile, time
from basic_layout_roi import classify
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
    im=Image.open(f)
    if im.size!=(722,256):raise SystemExit(f'Wrong screen pixel dimensions: {im.size}')
    roi=im.convert('RGB').crop((1,1,721,256))
    with ev.open('xb') as fd:roi.save(fd,format='PNG')
value,dist=classify(ev,base/'basic-visible-current.jpg',base/'basic-hidden-current.jpg')
if value!=('visible' if case.endswith('a') else 'hidden'):raise SystemExit(f'wrong Basic layout: {value} {dist}')
pre2=sp.run([binary,'--preflight'],check=True,capture_output=True,text=True,timeout=12).stdout
if 'preflight passed. No input sent.' not in pre2:raise SystemExit('unproven exact foreground after screenshot')
with meta.open('x') as jsonfile:
    json.dump(dict(case=case,side=side,phase=phase,index=int(idx),visible=value=='visible',epoch=time.time(),
                   method='existing Basic ROI classifier; exact foreground checks before and after the region capture',
                   evidence=ev.name,sha256=hashlib.sha256(ev.read_bytes()).hexdigest(),distances=dist,
                   ref_hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (base/'basic-visible-current.jpg',base/'basic-hidden-current.jpg')}),jsonfile)
print(name,value,dist,flush=True)
