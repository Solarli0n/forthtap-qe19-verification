#!/usr/bin/env python3
"""Quick Edit retest. One measurement per invocation. No implicit retries."""
import fcntl, re, csv, hashlib, json, math, os, statistics, subprocess, sys, time, uuid
from pathlib import Path
PROTOCOL="QE-Hidden-180-v1"
ROOT=Path(__file__).resolve().parent
LAB=Path.home()/'ForthTap-QE-Lab/catalog'
IMAGES=Path.home()/'ForthTap-QE-Lab/fixtures'
BIN=ROOT/'dist/QEInput'
TARGET={'Q1':.30,'Q2':20,'Q3':3,'Q4':-5,'Q5':.30,'Q6':35}
KEY={'Q1':13,'Q2':12,'Q3':12,'Q4':7,'Q5':13,'Q6':6}
IDS=['Q5b','Q6b']
def require(ok,msg):
    if not ok: raise ValueError(msg)
def digest(b):return hashlib.sha256(b).hexdigest()
def save(p,obj):
    tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,indent=2,allow_nan=False))
    tmp.replace(p)
def snapshot(q):
    token=uuid.uuid4().hex
    (LAB/'qe.request').write_text(token+' '+q)
    for _ in range(120):
        time.sleep(.1)
        p=LAB/'qe.response'
        if not p.exists():continue
        s=p.read_bytes()
        if not s.endswith(('\nEND-'+token).encode()):continue
        head,_,body=s.rpartition(b'\nEND-')
        line,_,protected=head.partition(b'\n')
        items=line.decode().split('\t')
        require(items[:2]==[token,'ok'] and protected,line.decode()[:150])
        result=dict(photo=int(items[2]),value=float(items[3]),protected=digest(protected))
        if q=='Q4':
            require(len(items)==6 and items[4] and items[5],'Q4 needs the QE-Hidden-180-v1 QARead geometry extension')
            result.update(geometry=items[4],aspect=items[5])
        return result
    raise TimeoutError('Start QARead in the synthetic catalog and check the active selection')
def validate(id,side,r):
    require(id in IDS and side in ('FT','LR'),'Not a target of this version')
    q=id[:2]
    require(set(r)<=set('center start end key reveal scroll crop'.split()),'Unknown route option')
    for field in ('center','start','end'):
        require(field in r and len(r[field])==2 and all(math.isfinite(v) for v in r[field]),'invalid point')
    if side=='FT':
        require(set(r)=={'center','start','end','key'},'Unexpected gesture fields')
        require(r.get('key')==KEY[q] and r['center']==r['start'],'Quick Edit binding/start mismatch')
        x,y=(b-a for a,b in zip(r['center'],r['end']))
        if q=='Q2':require(x>4 and y==0,'Temperature uses Q right, including 4 pt axis selection')
        if q=='Q3':require(y< -4 and x==0,'Tint uses Q up, including 4 pt axis selection')
        if q in ('Q1','Q5','Q6'):require(x>0 and y==0,'Use a horizontal rightward gesture')
        if q=='Q4':require(x==0 and y>0,'Use a vertical crop gesture')
    else:
        require('key' not in r and bool(r.get('crop'))==(q=='Q4'),'Wrong native route')
        require((bool(r.get('reveal')) or bool(r.get('scroll')))==id.endswith('b'),'Check hidden panel route')
def verify(a,b,target):
    return a['photo']==b['photo'] and a['protected']==b['protected'] and abs(b['value']-target)<1e-6
def display_number(text):
    text=text.strip().replace('−','-').replace(',','.')
    match=re.fullmatch(r'([+-]?)\s*(\d+(?:\.\d+)?)\s*(?:EV)?',text,re.I)
    require(match,'Expected one signed number, optionally followed by EV')
    value=float(''.join(match.groups()))
    require(math.isfinite(value),'Invalid reading')
    return value

def fingerprint():
    return digest(BIN.read_bytes()+Path(__file__).read_bytes())
def session(folder,create=False):
    path=folder/'protocol.txt'
    if create and not path.exists():
        require(not any(folder.glob('*.plan')) and not any(folder.glob('pilot-*.json')) and not any(folder.glob('measure-*.json')),'Use a fresh QE-Hidden-180-v1 session')
        require(not (folder/'diagnostic-plan.json').exists(),'No diagnostic sessions')
        with path.open('x') as f:f.write(PROTOCOL+'\n')
        with (folder/'fingerprint').open('x') as f:f.write(fingerprint())
    require(path.is_file() and path.read_text().strip()==PROTOCOL,'Expected a QE-Hidden-180-v1 session')

    require((folder/'fingerprint').read_text()==fingerprint(),'Changed coordinator or input binary')

# Common definition applies to preflight and both measured paths. No gate
# duration, sleep, drift or posting overhead is subtracted from elapsed time.
def pace(ev):
    seg=[e for e in ev if e['action']=='arrive']
    require(seg,'No movement telemetry')
    moves=[e for e in ev if e['action'] in ('move','drag')]
    require(len(seg)==len(moves),'Missing segment')
    for m,e in zip(moves,seg):
        d=e['distance']; n=max(2,math.ceil(d/16))
        require(d>0 and e['elapsed']>0 and e['nominalPace']==180 and e['steps']==n and
            math.isclose(d,math.hypot(e['x']-m['x'],e['y']-m['y'])) and
            math.isclose(e['actualPace'],d/e['elapsed']),'Bad movement telemetry')
        offsets=e['offsets']; completions=e['completionOffsets']
        require(len(offsets)==n and math.isclose(offsets[-1],e['elapsed']) and
            all(b-a+1e-8>=d/(180*n) for a,b in zip([0]+offsets,offsets)),'Early step or catch-up')
        require(len(completions)==len(offsets) and all(t>=sent for sent,t in zip(offsets,completions))
            and m['seconds']+completions[-1]<=e['seconds']+1e-8,'Invalid CGEvent dispatch/completion timeline')
        require(m['seconds']+e['elapsed']<=e['seconds']+1e-8 and
            e['gateStarted']+e['preGateSeconds']<=m['seconds']+1e-8 and
            e['gateStarted']>=ev[0]['seconds']-1e-8 and
            e['requiredGates']==(1 if d<=16 else n) and 0<=e['maxGateAge']<=.1,'Invalid gate timing')
    return sum(e['distance'] for e in seg)/sum(e['elapsed'] for e in seg)

def evidence(log):
    require(log.get('protocol')==PROTOCOL,'wrong protocol')
    ev=log['events']
    require(ev and ev[0]['action']=='start' and ev[0].get('protocolID')==PROTOCOL and ev[0].get('synthetic') is False,'live QE-Hidden-180-v1 evidence required')
    prep=ev[0].get('prepDelivery')
    require(prep and not prep['disabled'] and len(prep['observed'])==len(prep['posted'])==1,'Missing parked neutral event')
    a,b=prep['observed'][0],prep['posted'][0]
    require(a['tag']==b['tag'] and a['dx']==a['dy']==b['dx']==b['dy']==0,'Different parked neutral event')

    require(ev[-1]['action']=='end' and ev[-1]['seconds']==log['seconds'] and 0<log['seconds']<45,'timer')
    actions=[e['action'] for e in ev]
    require(all(a['seconds']<=b['seconds'] for a,b in zip(ev,ev[1:])),'nonmonotonic trace')
    require(log.get('runnerExit')==0,'runner failure')
    require('partial' not in actions and 'simulated-ready' not in actions and 'arrive' in actions,'incomplete motion')
    require(ev[0].get('tailMS')==100,'tail policy')
    pace(ev)
    require(all(e['checks']==e['requiredGates'] and e['preGateSeconds']>0 and
                0<=e['preGateAX']<=e['preGateSeconds'] and e['checkSeconds']>0
                for e in ev if e['action']=='arrive'),'missing full gate')
    lastIndex=len(actions)-1-actions[::-1].index('arrive')
    require(ev[lastIndex].get('actualTailMS',0)>=99.999 and
        ev[lastIndex+1]['seconds']-ev[lastIndex]['seconds']>=.099999,'missing release tail')
    if log['side']=='FT':
        key=log['route']['key']
        ready='brush-ready' if key==6 else 'bridge-ready'
        if key==13:require('hold-confirmed' in actions and actions.index('hold-confirmed')<actions.index(ready),'missing cursor hold')
        if key==6:require(ev[actions.index(ready)]['bridgeState'] in ['brush-armed','brush-claimed-ready'],'brush not armed')
        require(actions[1]=='down-'+str(key) and actions[-2]=='up-'+str(key) and actions[-3]=='arrive','key boundary')
        require(ready in actions and actions.index(ready)<len(actions)-3,'missing arming record')
        if key==12:
            choice='select-temperature' if log['id'].startswith('Q2') else 'select-tint'
            require(actions.count('arrive')==2 and 'axis-ready' in actions and choice in actions and actions.index('axis-ready')<actions.index(choice)<actions.index('arrive')<actions.index(ready),'axis sequence')
        else:require(actions.count('arrive')==1,'unexpected extra motion')
        i=actions.index(ready)+1
        if key==13:
            require(actions[i]=='before-motion-intent' and ev[i].get('requestTotal')==0,'nonzero or missing start intent')
            i+=1
        require(actions[i]=='move','move before ready')
    else:
        require([a for a in actions if a in ('arrive','scroll','baseline-field','press','release')]==['arrive','scroll','arrive','baseline-field','press','arrive','release'],'hidden order')
        require([[e['x'],e['y']] for e in ev if e['action']=='arrive']==[[1244,410],log['route']['start'],log['route']['end']],'hidden geometry')
        require(actions[lastIndex-1:lastIndex+2]==['drag','arrive','release'],'missing native drag')
        require(actions[-2]==('up-15' if log['id']=='Q4a' else 'release'),'native boundary')
    last=next(e for e in reversed(ev) if e['action']=='arrive')
    require(last['steps']>0 and last['elapsed']>0,'missing motion summary')
    for axis,i in [('dx',0),('dy',1)]:
        d=log['route']['end'][i]-log['route']['center'][i]
        require(abs(last[axis]-d)<=0.50000001,'posted travel differs from route')

