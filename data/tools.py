# -*- coding: utf-8 -*-
"""Keep each task within one input protocol and series."""
from study import base, results, matches, name, state, trial
import csv, io, json, statistics, sys
median=statistics.median
rows=list(map(json.loads,(base/'tool-events.jsonl').open()))
events={(r['case'],r['slot'],r['side']):r for r in rows}
assert len(rows)==len(events)==126
details={
 'S1':('Экспозиция и температура','Exposure and temperature','Обе настройки уже отмечены в Sync','Both settings selected in Sync'),
 'S2':('Экспозиция и температура','Exposure and temperature','В Sync ничего не отмечено','Nothing selected in Sync'),
 'S3':('Экспозиция и температура','Exposure and temperature','Часть отметок в Sync нужно изменить','Change a partial selection in Sync'),
 'S4':('Экспозиция и температура','Exposure and temperature','В Sync отмечено почти всё','Almost everything selected in Sync'),
 'A1':('Все настройки','All settings','В Sync уже отмечено всё','All settings selected in Sync'),
 'A2':('Все настройки','All settings','В Sync нужно нажать Check All','Click Check All in Sync'),
 'P1':('До нажатия кнопки','Time to reach the button','Одна точка старта, один клик','Same starting point, one click'),
}
for key,ru,en in [('SH2','Вся панель Basic','The entire Basic panel'),('SH3','Шесть настроек Tone','Six Tone settings')]:
 for variant in 'ab':
  details[key+variant]=(ru,en, 'В Sync уже выбраны нужные настройки' if variant=='a' else 'В Sync нужно изменить выбор',
                        'Settings selected in Sync' if variant=='a' else 'Change the selection in Sync')
for key,ru,en in [('AS1','Auto Sync уже включён','Auto Sync already on'),('AS2','Оставить Auto Sync включённым','Leave Auto Sync on'),('AS2t','Включить на время правки','Switch on for one edit')]:
 for variant in 'ab':
  details[key+variant]=(ru,en,'Ползунок Exposure '+('виден' if variant=='a' else 'скрыт'),'Exposure slider '+('visible' if variant=='a' else 'hidden'))
def labels(k,ru):
 if k in results:
  return name(k,ru),state(k,ru) if k.endswith('a') else ('Панель Basic свёрнута' if ru else 'Basic panel collapsed')
 return details[k][0::2] if ru else details[k][1::2]
measured=dict(results)
ids={k:matches[k] for k in results}
readback={}
press={}
def series(k):
 return '0.9.468' if k in results else '0.9.461' if k.startswith('AS') else 'Archive'
def auto(k):return k.startswith('AS')
for k in details:
 slots=sorted({i for c,i,s in events if c==k})
 assert len(slots)==(5 if auto(k) else 3)
 for i in slots:
  for side in ['FT','LR']:
   r=events[k,i,side]
   assert r['seconds']==(r['events'][-1][1]-r['events'][0][1])/1000
   if auto(k):assert r['ok']==(all(r[x] for x in ['safe','end_ok','target','eligible']) and r['delta_counts']=={'0.8':15})
 good=ids[k]=[i for i in slots if events[k,i,'FT']['ok'] and events[k,i,'LR']['ok']]
 def both(f):return [[f(events[k,i,side]) for i in good] for side in ('FT','LR')]
 x,y=both(lambda r:r['seconds'])
 a,b=median(x),median(y)
 measured[k]=[a,b,b-a,100*(b-a)/b,min(x),max(x),min(y),max(y)]
 if 'readback' in events[k,good[0],'FT']:
  readback[k]=[median(items) for items in both(lambda r:r['readback'])]
 press[k]=[median(items) for items in both(lambda r:sum(action=='click' for action,ms in r['events']))]
assert len(readback)==7 and len(measured)==21
for row in csv.DictReader((base/'INPUT-COUNTS.csv').open()):
 k=row['Condition']
 press[k]=[int(row[s+' discrete clicks'])+int(row[s+' drags']) for s in ('FT','LR')]
 for j,side in enumerate(('FT','LR')):
  for i in ids[k]:
   assert sum(e['action']=='press' for e in trial(k,i,side)['events'])==press[k][j]
def export(lang):
 ru=lang=='ru'
 def t(a,b):return a if ru else b
 out=io.StringIO(newline='')
 w=csv.writer(out,delimiter=';' if ru else ',')
 def put(items):w.writerow([str(v).replace('.',',') if ru and isinstance(v,float) else v for v in items])
 put(t(['ID','Задача','Старт','Серия','Пара','FT, с','LR, с','Статус','FT до проверки, с','LR до проверки, с','Проверка полей'],
       ['ID','Task','Start','Series','Pair','FT s','LR s','Status','FT readback s','LR readback s','Outcome check']))
 for k in details:
  for i in sorted({i for c,i,s in events if c==k}):
   a,b=events[k,i,'FT'],events[k,i,'LR']
   status=t('В расчёте','Included') if i in ids[k] else t('Исключена','Excluded')
   scope=t('Общие поля','Common fields') if a.get('outcome')=='common-fields' else t('Совпадение','Matched')
   put([k,*labels(k,ru),series(k) if auto(k) else t('Архив','Archive'),i,a['seconds'],b['seconds'],status,a.get('readback',''),b.get('readback',''),scope if i in ids[k] else t('Цель не достигнута','Missed target')])
 return out.getvalue().encode('utf-8-sig' if ru else 'utf8')
if __name__=='__main__':
 for lang in ('en','ru'):
  p=base/f'copy-and-sync-2026-12-18-{lang}.csv'
  if '--write' in sys.argv:p.write_bytes(export(lang))
  else:assert p.read_bytes()==export(lang)
 print('Checked 63 pairs for 17 additional conditions, 62 included.')
