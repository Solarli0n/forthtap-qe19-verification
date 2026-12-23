#!/usr/bin/env python3
"""Check the published QE19 numbers from the raw logs.

    python3 checks/check_numbers.py

Offline. Python 3.9 or later, standard library only. Reads files, writes nothing.

What it does:
  1. Checks every file in this pack against the published manifest data/CONTENTS.sha256.
  2. Runs the five scripts that were published with the data (data/*.py). They rebuild
     the public CSV files from the logs and stop if a single byte differs.
  3. Recomputes every median, difference and percentage again, with the code below,
     straight from the raw logs, and compares each one with the number printed on the
     site pages saved in site-snapshot/.
  4. Recomputes the few numbers that appear in the page text (for example "2.51 s").

Exit code 0 means every check passed. Anything else prints FAIL and the reason.

Options:
  --html FILE   Compare with a copy of a site page you saved yourself (repeatable).
                Use this to check the live site today: save the page, pass the file.
  --zip FILE    Also confirm that this pack holds the same bytes as the data zip
                published on the site (forthtap-data-2026-12-20.zip).
"""
import argparse, csv, hashlib, html, json, math, re, statistics, subprocess, sys, zipfile
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

if sys.version_info < (3, 9):
    raise SystemExit('Python 3.9 or later is needed.')

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data'
SITE = ROOT / 'site-snapshot'
FIXTURES = ROOT / 'fixtures'
median = statistics.median
problems = []


def fail(msg):
    problems.append(msg)
    print('  FAIL', msg)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def jsonl(name):
    with (DATA / name).open(encoding='utf-8') as f:
        return [json.loads(line) for line in f if line.strip()]


# ---------------------------------------------------------------- 1. integrity

def where(name):
    """Where a file named in the published manifest lives in this pack."""
    if name.startswith('fixtures/'):
        return FIXTURES / name[len('fixtures/'):]
    if name.endswith('.html'):
        return SITE / name
    return DATA / name


def check_files(zip_path=None):
    print('1. Files against the published manifest (data/CONTENTS.sha256)')
    checked, absent = 0, []
    for line in (DATA / 'CONTENTS.sha256').read_text(encoding='utf-8').splitlines():
        digest, name = line.split('  ', 1)
        path = where(name)
        if not path.exists():
            absent.append(name)
            continue
        checked += 1
        if sha256(path) != digest:
            fail(f'{name}: SHA-256 differs from the published manifest')
    print(f'  {checked} files match.' + (f' Listed but not in this pack: {", ".join(absent)}' if absent else ''))
    if zip_path:
        with zipfile.ZipFile(zip_path) as z:
            members = [m for m in z.namelist() if not m.endswith('/')]
            for m in members:
                if z.read(m) != where(m).read_bytes():
                    fail(f'{m}: differs from the copy in {zip_path}')
        print(f'  {len(members)} files in {Path(zip_path).name} are byte-identical to this pack.')


# ------------------------------------------------------- 2. published scripts

def run_published_scripts():
    print('2. The scripts published with the data')
    for script in ('study.py', 'extra.py', 'rotation.py', 'tools.py'):
        run = subprocess.run([sys.executable, '-B', script], cwd=DATA, capture_output=True, text=True)
        if run.returncode:
            fail(f'data/{script} stopped: {(run.stderr or run.stdout).strip().splitlines()[-1:]}')
        else:
            print(f'  data/{script}: {run.stdout.strip()}')
    ledger = subprocess.run([sys.executable, '-B', 'recompute_ledger.py', 'ATTEMPTS.jsonl'],
                            cwd=DATA, capture_output=True)
    if ledger.returncode or ledger.stdout != (DATA / 'RECOMPUTED.csv').read_bytes():
        fail('data/recompute_ledger.py output differs from data/RECOMPUTED.csv')
    else:
        print('  data/recompute_ledger.py: output equals data/RECOMPUTED.csv byte for byte')


# ------------------------------------------------------ 3. own recomputation
# Rules, as written on the method page:
#   pace 180 pt/s +-2% on every movement segment and over the whole path,
#   final hold of at least 100 ms, exact start and target values, protected
#   settings unchanged, reset confirmed; a pair counts only if both sides
#   pass and started from the same state. A primary result needs 10 formal
#   attempts per side, 2 of 3 calibrations per side and at least 8 pairs.

TARGET = {'Q1': 0.30, 'Q2': 20, 'Q3': 3}


def pace_ok(record, nominal, check_steps=True):
    moves = [e for e in record['events'] if e['action'] == 'arrive']
    if not moves:
        return False
    low, high = nominal * 0.98, nominal * 1.02
    for e in moves:
        if not low <= e['distance'] / e['elapsed'] <= high:
            return False
        if check_steps and (e['nominalPace'] != nominal or e['steps'] != max(2, math.ceil(e['distance'] / 16))):
            return False
    total = sum(e['distance'] for e in moves) / sum(e['elapsed'] for e in moves)
    return low <= total <= high


def primary_ok(d):
    """Eligibility of one attempt for the primary test (same rules as data/recompute_ledger.py)."""
    if not d or d['status'] != 'hit' or d['runnerExit'] != 0:
        return False
    ev = d['events']
    if ev[0]['action'] != 'start' or ev[-1]['action'] != 'end' or ev[-1]['seconds'] != d['seconds']:
        return False
    if ev[0]['tailMS'] != 100 or ev[0]['synthetic'] is not False:
        return False   # synthetic=False: input really went to the screen, not a simulation
    moves = [e for e in ev if e['action'] == 'arrive']
    if not pace_ok(d, 180) or moves[-1]['actualTailMS'] < 99.999:
        return False
    family, raw = d['case'][:2], d['raw']
    if family in TARGET:
        return (raw['before']['value'] == 0 and abs(raw['after']['value'] - TARGET[family]) < 1e-8
                and raw['before'] == raw['before2'] and raw['after'] == raw['after2']
                and raw['before']['protected'] == raw['after']['protected']
                and raw['reset'] == [raw['before']] * 2)
    before, after, reset = raw['before'], raw['after'], raw['reset']
    if not (len(before) == len(after) == 2 and before[0] == before[1] and after[0] == after[1]
            and before == reset and before[0]['protected'] == after[0]['protected']):
        return False
    if family == 'Q6':   # brush size is read from the interface: 20 -> 35 -> reset to 20
        return (before == after and bool(d['strictRaw']) and
                [[p['value'] for p in d[k]] for k in ('beforeUI', 'afterUI', 'resetUI')] == [[20, 20], [35, 35], [20, 20]])
    if family == 'Q5':
        return bool(d['targetUI'] and d['displayRawInBand'] and abs(4 * after[0]['value'] - .30) < .005 and d['strictRaw'])
    return False


def stats(pairs):
    ft = [f for f, _ in pairs]
    lr = [l for _, l in pairs]
    a, b = median(ft), median(lr)
    return dict(ft=a, lr=b, delta=b - a, pct=100 * (b - a) / b,
                ft_min=min(ft), ft_max=max(ft), lr_min=min(lr), lr_max=max(lr), n=len(pairs))


def primary(attempts):
    by = {}
    for a in attempts:
        by.setdefault(a['case'], {})[a['phase'], a['side'], a['slot']] = a
    out, ids = {}, {}
    for case, rec in sorted(by.items()):
        cal = [sum(primary_ok(rec.get(('cal', s, i))) for i in (1, 2, 3)) for s in ('FT', 'LR')]
        done = [sum(('formal', s, i) in rec for i in range(1, 11)) for s in ('FT', 'LR')]
        slots = []
        for i in range(1, 11):
            f, l = rec.get(('formal', 'FT', i)), rec.get(('formal', 'LR', i))
            if primary_ok(f) and primary_ok(l) and f['raw']['before'] == l['raw']['before']:
                slots.append(i)
        ids[case] = slots
        if done == [10, 10] and min(cal) >= 2 and len(slots) >= 8:
            out[case] = stats([(rec['formal', 'FT', i]['seconds'], rec['formal', 'LR', i]['seconds']) for i in slots])
            out[case]['planned'] = 10
    return out, ids


def additional(attempts, older):
    """Second table: all usable pairs of Q2a, Q2b, Q3a, Q5a, Q5b, Q6b (same rules as data/extra.py)."""
    formal = {(a['case'], a['phase'], a['slot'], a['side']): a for a in attempts}
    prior = {(r['id'], r['round'], r['side']): r for r in older}

    def record(case, slot, side):
        if case in ('Q5b', 'Q6b'):
            return prior.get((case, slot, side))
        return formal.get((case, 'cal' if case == 'Q5a' else 'formal', slot, side))

    def usable(case, r):
        old = case in ('Q5b', 'Q6b')   # build 0.9.462, commanded at 260 pt/s
        nominal = 260 if old else 180
        speeds = [r['pathPace']] + [e['distance'] / e['elapsed'] for e in r['events'] if e['action'] == 'arrive']
        if r['status'] != 'hit' or r['runnerExit'] or len(speeds) < 2 or any(abs(x / nominal - 1) > .02 for x in speeds):
            return False
        if old:
            a, b = r['before'], r['after']
            if a['protected'] != b['protected']:
                return False
            if case == 'Q6b':
                return b['initialUI'] == 20 and b['value'] == 35
            return b['initialUI'] == 0 and b['value'] == .30 and abs(b['raw'] * 4 - .30) < .005
        if case == 'Q5a':
            return (all(e['value'] == .30 for e in r['afterUI']) and
                    all(a['value'] == 0 and abs(b['value'] * 4 - .30) < .005 and a['protected'] == b['protected']
                        for a, b in zip(r['raw']['before'], r['raw']['after'])))
        return r['raw']['after']['value'] == (3 if case == 'Q3a' else 20)

    out = {}
    for case in ('Q2a', 'Q2b', 'Q3a', 'Q5a', 'Q5b', 'Q6b'):
        pairs = []
        for i in range(1, 11):
            f, l = record(case, i, 'FT'), record(case, i, 'LR')
            if f and l and usable(case, f) and usable(case, l) and f.get('raw', f)['before'] == l.get('raw', l)['before']:
                pairs.append((f['seconds'], l['seconds']))
        out[case] = stats(pairs)
    return out


def followup():
    """The 22 December follow-up on build 0.9.468 (data/followup-2026-12-22-*.csv).

    The same rules as the primary test: 2 of 3 calibrations per side, 10 formal
    slots, at least 8 pairs in which both sides reached the target. The run logs
    the pace check itself; this file keeps each slot's outcome and input time.
    Rows are named as on the site: Q1a-360 is Q1a at 360 pt/s, Q6b-S is the
    hidden Size slider reached by a short scroll at 180 pt/s.
    """
    with (DATA / 'followup-2026-12-22-pairs.csv').open(encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    with (DATA / 'followup-2026-12-22-summary.csv').open(encoding='utf-8') as f:
        summary = {(r['experiment'], r['pt_s']): r for r in csv.DictReader(f)}
    out = {}
    for site_id, case, speed in (('Q1a-360', 'Q1a', '360'), ('Q6b-S', 'Q6b-S', '180')):
        mine = [r for r in rows if r['experiment'] == case and r['pt_s'] == speed]
        cal = [sum(r[side + '_status'] == 'hit' for r in mine if r['phase'] == 'cal') for side in ('FT', 'LR')]
        formal = [r for r in mine if r['phase'] == 'formal']
        good = [r for r in formal if r['FT_status'] == r['LR_status'] == 'hit']
        if [r['paired'] == '1' for r in formal] != [r in good for r in formal]:
            fail(f'{site_id}: the "paired" column disagrees with the two outcomes')
        if len(formal) != 10 or min(cal) < 2 or len(good) < 8:
            fail(f'{site_id}: does not meet the rules (calibrations {cal}, {len(good)} of {len(formal)} pairs)')
            continue
        out[site_id] = stats([(float(r['FT_s']), float(r['LR_s'])) for r in good])
        out[site_id]['planned'] = 10
        s = summary[case, speed]
        if (s['status'], int(s['accepted_pairs'])) != ('accepted', len(good)) or \
                abs(float(s['savings_pct']) - out[site_id]['pct']) > 1e-9:
            fail(f'{site_id}: followup-2026-12-22-summary.csv disagrees with the pairs')
    found = ', '.join('%s %d pairs' % (k, v['n']) for k, v in out.items())
    print(f'  Follow-up of 22 December: {found}.')
    return out


def rotation():
    """Q4a: two pairs, Quick Edit against the crop corner, target -5 deg +-0.2 deg from 0 deg on Bulk-001."""
    routes = json.loads((DATA / 'rotation.json').read_text(encoding='utf-8'))
    for r in routes:
        seq = r['events']
        if not (r['photo'] == 'Bulk-001' and r['start'] == 0 and -5.2 <= r['angle'] <= -4.8
                and seq[0][0] == 'keyDown' and seq[-1][0] == 'keyUp'
                and (seq[-1][1] - seq[0][1]) / 1000 == r['seconds']):
            fail(f'rotation.json route {r["route"]} pair {r["pair"]} does not meet the stated rule')
    # Times are whole milliseconds; the median of two values is their mean.
    side = {k: [r['seconds'] for r in routes if r['route'] == k] for k in ('Quick Edit', 'Crop corner')}
    ms = {k: [round(v * 1000) for v in vs] for k, vs in side.items()}
    a, b = (Decimal(sum(ms[k])) / 2000 for k in ('Quick Edit', 'Crop corner'))
    return dict(ft=a, lr=b, delta=b - a, pct=100 * (b - a) / b,
                ft_min=min(side['Quick Edit']), ft_max=max(side['Quick Edit']),
                lr_min=min(side['Crop corner']), lr_max=max(side['Crop corner']), n=len(ms['Quick Edit']))


def copy_and_sync(events):
    """Copy, Selective Copy, Previous and Auto Sync: pairs where both sides passed (same rules as data/tools.py)."""
    rec = {(r['case'], r['slot'], r['side']): r for r in events}
    out, readback = {}, {}
    for case in dict.fromkeys(r['case'] for r in events):
        slots = sorted({s for c, s, _ in rec if c == case})
        for i in slots:
            for side in ('FT', 'LR'):
                r = rec[case, i, side]
                if r['seconds'] != (r['events'][-1][1] - r['events'][0][1]) / 1000:
                    fail(f'tool-events {case}/{i}/{side}: seconds differ from first-to-last input event')
        good = [i for i in slots if rec[case, i, 'FT']['ok'] and rec[case, i, 'LR']['ok']]
        out[case] = stats([(rec[case, i, 'FT']['seconds'], rec[case, i, 'LR']['seconds']) for i in good])
        if 'readback' in rec[case, good[0], 'FT']:
            readback[case] = {s: median([rec[case, i, s]['readback'] for i in good]) for s in ('FT', 'LR')}
    return out, readback


# --------------------------------------------------------- site comparison

def site_rows(path):
    """Every <tr id="..."> of a saved site page as {id: [cell texts]}."""
    page = path.read_text(encoding='utf-8')
    rows = {}
    for rid, body in re.findall(r'<tr[^>]*\bid="([^"]+)"[^>]*>(.*?)</tr>', page, flags=re.S):
        cells = re.findall(r'<td[^>]*>(.*?)</td>', body, flags=re.S)
        rows[rid] = [html.unescape(re.sub(r'<[^>]+>', ' ', c)).strip() for c in cells]
    return rows


NUM = r'[−-]?\d+(?:[.,]\d+)?'


def numbers(text):
    return [float(x.replace('−', '-').replace(',', '.')) for x in re.findall(NUM, text)]


def shown(value, places):
    """Round half up from the exact decimal written in the log, as the site does for display."""
    q = Decimal(1).scaleb(-places)
    return float(Decimal(repr(value) if isinstance(value, float) else value).quantize(q, rounding=ROUND_HALF_UP))


def compare(label, site_value, ours, places):
    if site_value is None:
        fail(f'{label}: number missing on the page')
        return False
    if abs(site_value - shown(ours, places)) < 1e-9:
        return True
    fail(f'{label}: page shows {site_value}, logs give {ours!r}')
    return False


def check_page(path, results, with_ranges):
    rows = site_rows(path)
    checked = 0
    for rid, cells in rows.items():
        if rid not in results:
            fail(f'{path.name}: row {rid} has no recomputed result')
            continue
        r = results[rid]
        values = cells[1:]                 # cell 0 is the task name, which holds numbers like +0.30
        ft, lr = numbers(values[0]), numbers(values[1])
        delta, pct = numbers(values[2]), numbers(values[3])
        places = 4 if rid == 'Q4a' and with_ranges else 3
        ok = compare(f'{path.name} {rid} ForthTap s', ft[0] if ft else None, r['ft'], places)
        ok &= compare(f'{path.name} {rid} Lightroom s', lr[0] if lr else None, r['lr'], places)
        ok &= compare(f'{path.name} {rid} delta s', delta[0] if delta else None, r['delta'], 3)
        ok &= compare(f'{path.name} {rid} percent', pct[0] if pct else None, r['pct'], 2)
        if with_ranges:
            for (lo, hi), side in ((ft[1:3], 'ft'), (lr[1:3], 'lr')):
                ok &= compare(f'{path.name} {rid} {side} min', lo, r[side + '_min'], 3)
                ok &= compare(f'{path.name} {rid} {side} max', hi, r[side + '_max'], 3)
            pairs = values[4].replace(' ', '')
            expected = f"{r['n']}/{r['planned']}" if 'planned' in r else str(r['n'])
            if pairs != expected:
                fail(f'{path.name} {rid} pairs: page shows {pairs}, logs give {expected}')
                ok = False
        checked += ok
    return checked, len(rows)


def text_claims(attempts, ids, readback, pages):
    """Numbers stated in the running text of the pages."""
    inc = ids['Q1a']
    lr = [a for a in attempts if a['case'] == 'Q1a' and a['side'] == 'LR' and a['phase'] == 'formal' and a['slot'] in inc]
    ft = [a for a in attempts if a['case'] == 'Q1a' and a['side'] == 'FT' and a['phase'] == 'formal' and a['slot'] in inc]
    arrive = lambda r: [e for e in r['events'] if e['action'] == 'arrive']
    claims = [
        ('method.html', 'Q1a: Quick Edit pointer travel', 'moved 60 points with Quick Edit',
         {round(sum(e['distance'] for e in arrive(r))) for r in ft} == {60}),
        ('method.html', 'Q1a: Lightroom pointer travel', 'about 457 points with the Exposure slider',
         {round(sum(e['distance'] for e in arrive(r))) for r in lr} == {457}),
        ('method.html', 'Q1a: median travel to the slider', 'took a median of 2.51 s',
         shown(median(arrive(r)[0]['elapsed'] for r in lr), 2) == 2.51),
        ('index.html', 'A1: Lightroom verified sooner', 'Lightroom reached the verified result 0.551 s sooner',
         shown(readback['A1']['FT'] - readback['A1']['LR'], 3) == 0.551),
        ('index.html', 'P1: Lightroom verified sooner', 'Lightroom reached the verified result 0.294 s sooner',
         shown(readback['P1']['FT'] - readback['P1']['LR'], 3) == 0.294),
    ]
    good = 0
    for page, label, phrase, ok in claims:
        text = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', (SITE / page).read_text(encoding='utf-8'))))
        if phrase not in text:
            fail(f'{page}: phrase not found: "{phrase}"')
        elif not ok:
            fail(f'{label}: the logs do not give "{phrase}"')
        else:
            good += 1
            print(f'  OK  {label}: "{phrase}"')
    return good, len(claims)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--html', action='append', default=[], type=Path)
    ap.add_argument('--zip', type=Path)
    args = ap.parse_args()

    check_files(args.zip)
    run_published_scripts()

    print('3. Medians recomputed here from the raw logs, compared with the site pages')
    attempts = jsonl('ATTEMPTS.jsonl')
    main_results, ids = primary(attempts)
    with (DATA / 'MATRIX.csv').open(encoding='utf-8') as f:
        for row in csv.DictReader(f):
            listed = [int(x) for x in row['Included pair IDs'].split()]
            if row['Status'] == 'Included' and listed != ids[row['ID']]:
                fail(f"{row['ID']}: MATRIX.csv lists pairs {listed}, logs give {ids[row['ID']]}")
            if (row['Status'] == 'Included') != (row['ID'] in main_results):
                fail(f"{row['ID']}: status in MATRIX.csv disagrees with the threshold")
    print(f'  Primary test: {len(main_results)} of 11 conditions meet the threshold '
          f'({", ".join(main_results)}), {sum(len(ids[k]) for k in main_results)} pairs.')
    extra = additional(attempts, jsonl('quick-462.jsonl'))
    tools, readback = copy_and_sync(jsonl('tool-events.jsonl'))
    everything = {**extra, **tools, 'Q4a': rotation(), **main_results, **followup()}

    pages = [(SITE / 'method.html', True), (SITE / 'index.html', False)]
    pages += [(p, 'method' in p.name or 'benchmark-methodology' in p.name) for p in args.html]
    total_ok = total = 0
    for path, ranges in pages:
        ok, n = check_page(path, everything, ranges)
        total_ok, total = total_ok + ok, total + n
        print(f'  {path.name}: {ok} of {n} table rows match '
              f'({"time, range, difference, percent, pairs" if ranges else "time, difference, percent"})')

    print('4. Numbers in the page text')
    claims_ok, claims = text_claims(attempts, ids, readback, pages)

    print()
    print(f'{"ID":6} {"ForthTap s":>11} {"Lightroom s":>12} {"LR-FT s":>9} {"less %":>8} {"pairs":>6}')
    for k in ['Q1a', 'Q1b', 'Q3b', 'Q6a', 'Q2a', 'Q2b', 'Q3a', 'Q4a', 'Q5a', 'Q5b', 'Q6b'] + list(tools):
        r = everything[k]
        print(f"{k:6} {float(r['ft']):11.4f} {float(r['lr']):12.4f} {float(r['delta']):9.4f} {float(r['pct']):8.2f} {r['n']:>6}")
    print()
    if problems:
        print(f'FAIL: {len(problems)} problem(s). See the lines marked FAIL above.')
        sys.exit(1)
    print(f'PASS: {total_ok} table rows on {len(pages)} pages and {claims_ok} text figures '
          f'agree with the raw logs. 0 problems.')


if __name__ == '__main__':
    main()
