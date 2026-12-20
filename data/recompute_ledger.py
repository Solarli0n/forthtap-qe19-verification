"""Recompute paired medians from the scrubbed attempt ledger; full disposition audit requires private evidence."""
from collections import defaultdict
from statistics import median
import csv,json,math,sys
TARGET={'Q1':.30,'Q2':20,'Q3':3}
if not __debug__:
    raise RuntimeError("Run with Python assertions enabled")
by=defaultdict(dict)
def approx(a,b):return abs(a-b)<1e-8
def accepted(d,basis):
    if not d or d['status']!='hit':return False
    t=d['seconds']; assert t>0 and math.isfinite(t) and d['runnerExit']==0
    e=d['events']; assert e and e[0]['action']=='start' and e[-1]['action']=='end' and e[-1]['seconds']==t
    assert e[0]['tailMS']==100 and e[0]['synthetic'] is False
    moves=[v for v in e if v['action']=='arrive']
    assert moves and moves[-1]['actualTailMS']>=99.999
    for v in moves:
        assert 176.4<=v['distance']/v['elapsed']<=183.6 and v['nominalPace']==180
        assert v['steps']==max(2,math.ceil(v['distance']/16))
    assert 176.4<=sum(v['distance'] for v in moves)/sum(v['elapsed'] for v in moves)<=183.6
    fam=d['case'][:2];raw=d['raw']
    if fam in TARGET:
        assert raw['before']['value']==0 and approx(raw['after']['value'],TARGET[fam])
        assert raw['before']==raw['before2'] and raw['after']==raw['after2']
        assert raw['before']['protected']==raw['after']['protected']
        assert raw['reset']==[raw['before']]*2
        return True
    b,c,r=[raw[k] for k in ('before','after','reset')]
    assert len(b)==2 and len(c)==2 and b[0]==b[1] and c[0]==c[1] and b==r and b[0]['protected']==c[0]['protected']
    if fam=='Q6':
        assert b==c and d['strictRaw']
        assert [[p['value'] for p in d[k]] for k in ('beforeUI','afterUI','resetUI')]==[[20,20],[35,35],[20,20]]
        return True
    if fam=='Q5':
        assert d['targetUI'] and d['displayRawInBand'] and abs(4*c[0]['value']-.30)<.005
        return bool(d['strictRaw']) if basis=='strict' else True
    return False
for line in open(sys.argv[1]):
    d=json.loads(line);dest=by[d['protocol'],d['case']]
    if d['case'][:2] in ('Q2','Q3'):
        for field in ('otherBefore','otherAfter'):
            axis=d['raw'][field]
            if type(axis) not in (int,float) or axis!=0:
                raise ValueError('Missing or changed second WB axis')
    key=d['phase'],d['side'],d['slot']
    if key in dest:raise ValueError('Duplicate numbered attempt')
    dest[key]=d
w=csv.writer(sys.stdout);w.writerow(['protocol','condition','basis','LR cal','FT cal','valid pairs','LR s','FT s','LR - FT s','Less time %','LR / FT'])
for (protocol,case),data in sorted(by.items(),key=lambda z:(z[0][1],z[0][0])):
    for basis in ('strict','screen only') if case.startswith('Q5') else ('exact',):
        cal=[sum(accepted(data.get(('cal',s,i)),basis) for i in range(1,4)) for s in ('LR','FT')]
        pairs=[]
        for i in range(1,11):
            a,b=[data.get(('formal',s,i)) for s in ('LR','FT')]
            if not (accepted(a,basis) and accepted(b,basis)):continue
            if a['raw']['before']!=b['raw']['before']:continue
            if case.startswith('Q5') and abs(4*(a['raw']['after'][0]['value']-b['raw']['after'][0]['value']))>=.005:continue
            pairs.append((a['seconds'],b['seconds']))
        complete=all(('formal',s,i) in data for s in ('LR','FT') for i in range(1,11))
        stats=['']*5
        if complete and min(cal)>=2 and len(pairs)>=8:
            l,r=map(median,zip(*pairs));stats=[l,r,l-r,100*(l-r)/l,l/r]
        w.writerow([protocol,case,basis,*cal,len(pairs),*stats])
