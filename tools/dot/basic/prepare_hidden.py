"""One untimed Basic collapse only after captured visible cue + exact reset. No estimator edits."""
import json,re,subprocess as sp,sys,time
from pathlib import Path
import run as runner
d=Path(__file__).resolve().parent
night=runner.NIGHT;out=night/'runs/basic-468-180-v1'
checkdir=out.parent/'basic-b-visible-prep'
c,side,phase,i=sys.argv[1:]; i=int(i)
if c not in ('Q1b','Q2b','Q3b') or side!='LR' or phase not in ('cal','formal') or not 1<=i<=(3 if phase=='cal' else 10):
    raise SystemExit('unexpected prep scope')
if not  (night/'codex/BASIC-B.md').is_file(): raise SystemExit('missing controlled preparation evidence')
if (out/f'{phase}-{c}-{side}-{i:02}.started').exists():raise SystemExit('slot already used')
if not all(0<=time.time()-p.stat().st_mtime<1800 and str(runner.MODULE) in p.read_text() and 'This plug-in is currently disabled.' in p.read_text()
           for p in (out/'LR-disabled-1.ax.txt',out/'LR-disabled-2.ax.txt')):raise SystemExit('native proofs invalid')
if any(s.endswith('/Contents/MacOS/ForthTap') for s in sp.check_output(['/bin/ps','-ax','-o','comm='],text=True).splitlines()):raise SystemExit('native app active')
ref=json.loads((out/f'cal-{c[:2]}a-LR-01.json').read_text())['before']
q=c[:2]
def stable():
    return runner.qe.snapshot(q)==ref==runner.qe.snapshot(q)
if not stable():raise SystemExit('synthetic baseline mismatch')
sp.run([sys.executable,'-B',d/'layout_capture_v3.py',checkdir,q+'a',side,phase,str(i)],check=True)
sp.run([out/'CheckNeutral'],check=True)
if not stable():raise SystemExit('synthetic baseline changed before setup')
sp.run(['/usr/bin/shasum','-c',out/'prep-hidden.sha256'],cwd=night,check=True,stdout=sp.DEVNULL)
sp.run([d/'prep-hidden/CollapseBasic','--collapse-visible-only'],check=True)
sp.run([out/'CheckNeutral'],check=True)
if not stable():raise SystemExit('synthetic baseline changed during setup')
sp.run([sys.executable,'-B',d/'layout_capture_v3.py',out,c,side,phase,str(i)],check=True)
