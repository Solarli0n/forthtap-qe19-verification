"""One untimed matched layout check, no timed inputs or attempts."""
from pathlib import Path
import sys,time,json,fcntl
night=Path(__file__).resolve().parents[2]; sys.path.insert(0,str(night/'dot/mask'))
import slots as m
s=sys.argv[1]
state=night/'runs/hidden-468-180-v1'
m.req(s in m.SIDES and 'Приоритет Q6b' in (night/'codex/REPLY-11.md').read_text(),'probe authorization')
def req(x,mess):m.req(x,mess)
def label(q,key):return m.layout.y_label(q,state/f'{s}-{key}.label.png')
def cap(key):m.layout.capture(state/f'{s}-{key}.pane.png',885,122,377,387)
def wheel(*xs):
    for x in xs:
        r=m.runner.run(m.here/'scroll-positioned/MaskScroll',x);req(m.runner.ok(r),'untimed guarded wheel refused')
def ui(q,key):return [m.layout.read(q,state/f'{s}-{key}-{i}') for i in (1,2)]
def values(q,key,value):
    a=ui(q,key);req(all(x['value']==value and x['detected_y']=={'Q6':252,'Q5':382}[q] for x in a),f'number or geometry mismatch {q} {key} {a}')
    return a
with (night/'dot/live-operator.lock').open('a') as lock:
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    m.state();m.guard(s)
    summary={}
    r=state/f'{s}-probe.json'
    req(not r.exists(),'probe already exists')
    m.bound('Q6')
    original=m.raw('Q5');full=m.raw('Q6')
    req(original[0]['value']==.11,'mask original out of scope')
    summary['before']=dict(mask=original,develop=full)
    wheel(50); summary['originalSize']=values('Q6','original-size',2.7)
    size_set=False
    try:
        m.edit(s,'Q6','20');size_set=True
        summary['size20']=values('Q6','size20',20)
        wheel(-1,-1);cap('Q6b-hidden')
        summary['Q6bHiddenLabel']=label('Q6','Q6b-hidden')
        req(summary['Q6bHiddenLabel']['confidence']<.82 and m.raw('Q6')==full,'Size is not hidden or Develop changed')
        wheel(50);cap('Q6b-revealed')
        summary['Q6bRevealed']=values('Q6','Q6b-revealed',20)
        req(m.raw('Q6')==full and m.raw('Q5')==original,'reveal affected Develop')
    finally:
        if size_set:
            if 'Q6bRevealed' not in summary:wheel(50)
            values('Q6','before-restore',20)
            req(m.raw('Q6')==full and m.raw('Q5')==original,'cannot safely restore unexpected fixture')
            act=m.runner.run(m.here/'restore-size/RestoreInitialBrush','Q6','2,7')
            req(m.runner.ok(act),'size restore refused')
            time.sleep(.65)
            summary['sizeRestored']=values('Q6','size-restored',2.7)
    cap('Q5b-hidden')
    summary['Q5bHiddenLabel']=label('Q5','Q5b-hidden')
    req(summary['Q5bHiddenLabel']['confidence']<.82 and m.raw('Q5')==original,'Q5 is not fully outside expected strip')
    wheel(-1);cap('Q5a-visible')
    summary['Q5aVisible']=values('Q5','Q5a-visible',.44)
    req(m.raw('Q5')==original and m.raw('Q6')==full,'probe changed Develop')
    wheel(50)
    summary['sizeAfterQ5']=values('Q6','size-after-q5',2.7)
    wheel(-1)
    summary['Q5aVisibleRepeat']=values('Q5','Q5a-visible-repeat',.44)
    m.guard(s);m.runner.output(r,summary)
    print(s,'Q6b hidden/reveal verified by values; Q5a Y382 twice; saved complete pane images, Size and Develop restored')
