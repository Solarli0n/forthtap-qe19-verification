#!/usr/bin/env python3
"""Dry run: build the timing tools and simulate every route. Posts no keyboard or mouse input.

    python3 checks/dry_run.py

Needs a Mac with the Xcode command line tools (swiftc, codesign). Does not need
Lightroom, ForthTap, a catalog or any macOS permission. Works in a temporary copy
and leaves this folder unchanged.

The tools are started with --simulate. In that mode QEInput keeps a simulated clock
and skips the call that would post an event (see post() in Sources/main.swift:
`if live && !rehearsal { e.post(...) }`, and `live` is false with --simulate).
Every simulated log starts with synthetic=true. The script stops if one does not.

Simulated seconds are the planned timeline at 180 pt/s with the fixed waits. They are
not measurements. Real times come only from a live run on a test Mac.
"""
import json, math, platform, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / 'tools' / 'codex'
ROUTES = ROOT / 'routes'


def stop(msg):
    raise SystemExit('DRY RUN STOPPED: ' + msg)


def main():
    if platform.system() != 'Darwin':
        stop('the timing tools are macOS programs. The number check (checks/check_numbers.py) runs anywhere.')
    for tool in ('swiftc', 'codesign'):
        if not shutil.which(tool):
            stop(f'{tool} not found. Install the Xcode command line tools: xcode-select --install')

    # The route files in routes are the ones compiled into each tool.
    for group in ('input180', 'mask393', 'hidden180'):
        ours = sorted(p.name for p in (ROUTES / group).glob('*.json'))
        theirs = sorted(p.name for p in (TOOLS / group / 'routes').glob('*.json'))
        if ours != theirs or any((ROUTES / group / n).read_bytes() != (TOOLS / group / 'routes' / n).read_bytes() for n in ours):
            stop(f'routes/{group} differs from the routes compiled into tools/codex/{group}')

    with tempfile.TemporaryDirectory(prefix='qe19-dry-') as tmp:
        work = Path(tmp) / 'codex'
        shutil.copytree(TOOLS, work)
        print('1. Build each tool and run its own simulation tests')
        for group in ('input180', 'mask393', 'hidden180', 'undo'):
            run = subprocess.run(['bash', str(work / group / 'build.sh')], capture_output=True, text=True)
            if run.returncode:
                stop(f'{group}/build.sh failed:\n{run.stdout}\n{run.stderr}')
            last = [l for l in run.stdout.splitlines() if l.strip()]
            print(f'   {group:10} built. {" / ".join(last[-2:]) if last else ""}')

        print('2. Simulate every published route (no input posted)')
        print(f'   {"tool":10} {"route":9} {"moves":>5} {"clicks":>6} {"path pt":>8} {"pace pt/s":>9} {"simulated s":>11}')
        count = 0
        for group in ('input180', 'mask393', 'hidden180'):
            binary = work / group / 'dist' / 'QEInput'
            for route in sorted((ROUTES / group).glob('*.json')):
                run = subprocess.run([str(binary), '--simulate', str(route)], capture_output=True)
                if run.returncode:
                    stop(f'{group}/{route.name}: {run.stderr.decode(errors="replace").strip()}')
                events = json.loads(run.stdout)
                if events[0].get('synthetic') is not True:
                    stop(f'{group}/{route.name}: log is not marked synthetic. Do not continue.')
                moves = [e for e in events if e['action'] == 'arrive']
                distance = sum(e['distance'] for e in moves)
                pace = distance / sum(e['elapsed'] for e in moves)
                if not math.isclose(pace, 180, rel_tol=1e-6):
                    stop(f'{group}/{route.name}: simulated pace {pace:.3f} pt/s, expected 180')
                clicks = sum(e['action'] == 'press' for e in events)
                print(f'   {group:10} {route.stem:9} {len(moves):5} {clicks:6} {distance:8.1f} {pace:9.1f} {events[-1]["seconds"]:11.3f}')
                count += 1
    print(f'\nPASS: {count} routes simulated, every log marked synthetic=true. No input was posted.')
    print('Simulated seconds are a planned timeline, not a result. Coordinates belong to the original')
    print('1280 x 800 point workspace; check them against your own layout before any live run.')


if __name__ == '__main__':
    main()
