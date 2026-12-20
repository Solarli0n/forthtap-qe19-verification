# -*- coding: utf-8 -*-
"""Verify the frozen trial register and generate the two public CSVs per language."""
import csv, io, json, statistics, subprocess, sys
from pathlib import Path
if not __debug__:
    raise SystemExit('Run with assertions enabled')
base=Path(__file__).resolve().parent
def read(name):
    with (base/name).open(encoding='utf-8-sig',newline='') as f:
        return list(csv.reader(f))[1:]
original={r[0]:r for r in read('QE-MATRIX.csv') if r[5]!='screen only'}
recomputed={r[1]:r for r in read('RECOMPUTED.csv') if r[2]!='screen only'}
logs=[json.loads(line) for line in (base/'ATTEMPTS.jsonl').read_text().splitlines()]
entries={(a['case'],a['phase'],a['slot'],a['side']):a for a in logs}
assert len(original)==11 and len(logs)==len(entries)==183
assert sum(a['phase']=='cal' for a in logs)==51
def check_ledger():
    out=subprocess.check_output([sys.executable,'-B','recompute_ledger.py','ATTEMPTS.jsonl'],cwd=base)
    assert out==(base/'RECOMPUTED.csv').read_bytes()

def trial(k,i,s):
    return entries.get((k,'formal',i,s))
def valid(k,i):
    a,b=[trial(k,i,s) for s in ('FT','LR')]
    return bool(a and b and a['status']==b['status']=='hit' and a['raw']['before']==b['raw']['before'])
matches={}
results={}
for k,row in original.items():
    pairs=[i for i in range(1,11) if valid(k,i)]
    matches[k]=pairs
    assert len(pairs)==int(row[10])
    counts=[sum(trial(k,i,s) is not None for i in range(1,11)) for s in ('LR','FT')]
    assert counts==list(map(int,row[8:10]))
    if k in recomputed:
        assert recomputed[k][3:6]==row[6:8]+[row[10]]
    passes=counts==[10,10] and min(map(int,row[6:8]))>=2 and len(pairs)>=8
    assert passes==(row[12]=='qualifies')==bool(row[13])
    if not passes:
        assert not any(row[13:18])
        continue
    ft,lr=[[trial(k,i,s)['seconds'] for i in pairs] for s in ('FT','LR')]
    x,y=statistics.median(ft),statistics.median(lr)
    stats=[y,x,y-x,100*(y-x)/y,y/x]
    assert stats==list(map(float,row[13:18]))==list(map(float,recomputed[k][6:]))
    results[k]=[x,y,y-x,100*(y-x)/y,min(ft),max(ft),min(lr),max(lr)]
assert list(results)==['Q1a','Q1b','Q3b','Q6a']
assert sum(len(matches[k]) for k in results)==37
def name(k,ru):
    if ru:
        return {'Q1':'Экспозиция +0,30 EV','Q2':'Температура +20','Q3':'Оттенок +3','Q4':'Поворот −5°','Q5':'Экспозиция маски +0,30 EV','Q6':'Размер кисти 20 → 35'}[k[:2]]
    return {'Q1':'Exposure +0.30 EV','Q2':'Temperature +20','Q3':'Tint +3','Q4':'Rotation −5°','Q5':'Mask exposure +0.30 EV','Q6':'Brush size 20 to 35'}[k[:2]]
def state(k,ru):
    if k=='Q4a':return 'Кадрирование' if ru else 'Crop'
    if ru:return 'Ползунок виден' if k[-1]=='a' else 'Ползунок скрыт'
    return 'Slider visible' if k[-1]=='a' else 'Slider hidden'
def export(lang):
    ru=lang=='ru'
    def t(a,b):return a if ru else b
    def encode(rows):
        out=io.StringIO(newline='')
        w=csv.writer(out,delimiter=';' if ru else ',')
        for row in rows:
            w.writerow([str(v).replace('.',',') if ru and isinstance(v,float) else v for v in row])
        return out.getvalue().encode('utf-8-sig' if ru else 'utf8')
    table=[t(['ID','Задача','Старт','Сборка','Калибровки FT','Калибровки LR','Попытки FT','Попытки LR','Подходящие пары','Запланировано','Номера пар в расчёте','Медиана FT, с','Медиана LR, с','LR минус FT, с','Разница, %','FT мин., с','FT макс., с','LR мин., с','LR макс., с','Статус'],
             ['ID','Task','Start','Build','FT calibrations passed','LR calibrations passed','FT attempts','LR attempts','Eligible pairs','Planned','Included pair IDs','FT median s','LR median s','LR minus FT s','Difference %','FT min s','FT max s','LR min s','LR max s','Status'])]
    slots=[t(['ID','Сборка','Номер пары','FT, с','LR, с','Статус','FT проверка','LR проверка'],
             ['ID','Build','Pair ID','FT seconds','LR seconds','Status','FT check','LR check'])]
    for k,row in original.items():
        status=t('В расчёте','Included') if k in results else t('Ниже порога','Below threshold') if int(row[8]) else t('Без основной серии','No formal trials')
        table.append([k,name(k,ru),state(k,ru),'0.9.468',row[7],row[6],row[9],row[8],len(matches[k]),10,
                      ' '.join(map(str,matches[k])) if k in results else '',*results.get(k,['']*8),status])
        for i in range(1,11):
            a,b=[trial(k,i,s) for s in ('FT','LR')]
            def time(x):return x.get('seconds') if x else ''
            def check(x):
                if not x:return t('Без запуска','Unstarted')
                reason=x.get('reason') or x['status']
                return {'hit':'Успешно','target':'Промах','speed':'Скорость вне допуска','reset helper refused':'Сброс не подтверждён'}[reason] if ru else reason
            flag=status if i in matches[k] else t('Исключена','Excluded') if a and b else t('Без пары','Unpaired') if a or b else t('Без запуска','Unstarted')
            slots.append([k,'0.9.468',i,time(a),time(b),flag,check(a),check(b)])
    return {t('MATRIX-RU.csv','MATRIX.csv'):encode(table),f'pairs-2026-12-20-{lang}.csv':encode(slots)}
if __name__=='__main__':
    check_ledger()
    for lang in ('ru','en'):
        for name_,content in export(lang).items():
            if '--write' in sys.argv:(base/name_).write_bytes(content)
            else:assert (base/name_).read_bytes()==content,name_
    print('183 records, 11 conditions, 37 included pairs, 4 results. Both CSV sets agree with the original protocol.')
