# -*- coding: utf-8 -*-
"""Separate descriptive series. Leave the primary report and its eligibility rule intact."""
import csv, io, json, statistics, sys
from study import base, name, state, entries, matches
prior={(r['id'],r['round'],r['side']):r for r in map(json.loads,(base/'quick-462.jsonl').open())}
assert len(prior)==26
def pace(r,v):
    speeds=[r['pathPace']]+[e['distance']/e['elapsed'] for e in r['events'] if e['action']=='arrive']
    return len(speeds)>1 and all(abs(x/v-1)<=.02 for x in speeds)
def check(k,r):
    old=k in ['Q5b','Q6b']
    if r['status']!='hit' or r['runnerExit'] or not pace(r,260 if old else 180):return False
    if old:
        assert r['events'][-1]['action']=='end' and r['events'][-1]['seconds']==r['seconds']
        a,b=r['before'],r['after']
        if a['protected']!=b['protected']:return False
        if k=='Q6b':return b['initialUI']==20 and b['value']==35
        return b['initialUI']==0 and b['value']==.30 and abs(b['raw']*4-.30)<.005
    if k=='Q5a':
        return (all(e['value']==.30 for e in r['afterUI']) and
           all(a['value']==0 and abs(b['value']*4-.30)<.005 and a['protected']==b['protected']
               for a,b in zip(r['raw']['before'],r['raw']['after'])))
    return r['raw']['after']['value']==(3 if k=='Q3a' else 20)
def record(k,i,s):
    if k in ['Q5b','Q6b']:return prior.get((k,i,s))
    return entries.get((k,'cal' if k=='Q5a' else 'formal',i,s))
extra={}
pairs={}
clicks={}
build={}
slots={}
for k,n in [('Q2a',5),('Q2b',4),('Q3a',4),('Q5a',2),('Q5b',2),('Q6b',10)]:
    build[k]='0.9.462' if k in ['Q5b','Q6b'] else '0.9.468'
    slots[k]=[]
    pairs[k]=[]
    for i in range(1,11):
        a,b=[record(k,i,s) for s in ('FT','LR')]
        if a is None and b is None:continue
        slots[k].append(i)
        if a and b and check(k,a) and check(k,b) and a.get('raw',a)['before']==b.get('raw',b)['before']:
            pairs[k].append(i)
    assert len(pairs[k])==n,(k,pairs[k])
    if k in ['Q2a','Q2b','Q3a']:assert pairs[k]==matches[k]
    sides=[[record(k,i,s) for i in pairs[k]] for s in ('FT','LR')]
    times=[[r['seconds'] for r in side] for side in sides]
    a,b=map(statistics.median,times)
    extra[k]=[a,b,b-a,100*(b-a)/b,*[v(side) for side in times for v in (min,max)]]
    clicks[k]=[]
    for side in sides:
        counts={sum(e['action']=='press' for e in r['events']) for r in side}
        assert len(counts)==1
        clicks[k].append(counts.pop())
def export(lang):
    ru=lang=='ru'
    out=io.StringIO(newline='')
    w=csv.writer(out,delimiter=';' if ru else ',')
    w.writerow(['ID','Задача','Старт','Сборка','Серия','Пара','FT, с','LR, с','Статус'] if ru else
               ['ID','Task','Start','Build','Series','Pair','FT s','LR s','Status'])
    for k in extra:
        for i in slots[k]:
            group={'Q5a':'calibration','Q5b':'pilot'}.get(k,'formal')
            st=('В расчёте' if ru else 'Included') if i in pairs[k] else ('Исключена' if ru else 'Excluded')
            def number(r):
                if not r or r['seconds'] is None:return ''
                value=str(r['seconds'])
                return value.replace('.',',') if ru else value
            w.writerow([k,name(k,ru),state(k,ru),build[k],group,i,*[number(record(k,i,s)) for s in ('FT','LR')],st])
    return out.getvalue().encode('utf-8-sig' if ru else 'utf8')
if __name__=='__main__':
    for lang in ('en','ru'):
        p=base/f'additional-quick-edit-{lang}.csv'
        if '--write' in sys.argv:p.write_bytes(export(lang))
        else:assert p.read_bytes()==export(lang)
    print('Supplementary results:',pairs)
