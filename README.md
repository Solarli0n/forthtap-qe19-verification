# ForthTap QE19: verification pack

ForthTap is a Mac app for Lightroom Classic. QE19 is our scripted speed study from 18–20 December 2026. It timed the same edit two ways: with ForthTap Quick Edit (hold a key and move the mouse over the photo) and with Lightroom's own sliders. Both routes had the same start, the same photo and the same cursor speed, 180 points per second.

This pack lets you check our numbers yourself. It has two parts that age differently:

1. **Check our numbers.** One offline command recomputes every published median and percentage from the raw logs. It works on any computer with Python, today and in ten years.
2. **Repeat the test.** The prompt, scripts, routes and photos we used, for a new run on your own Mac. That is a new, dated experiment.

## How the study was run

An AI agent drove local scripts. The scripts did the timing.

- **OpenAI Dot** (default model; the logs do not record the exact model ID) managed the test catalog and ran the scenarios.
- **OpenAI Codex** with GPT-6.3 Astra (`gpt-6.3-astra`) checked the method and the measurement logs.
- Local scripts on the Mac posted every key press and mouse movement and timed them, from the first input to the last release. The agents' response time is never inside a timing.

The Lightroom block ran first with ForthTap quit and its plug-in disabled, then the ForthTap block. The full method is on the method page (`site-snapshot/method.html`) and in `data/README.md`.

## 1. Check our numbers

Needs Python 3.9 or later. No packages, no internet, no Lightroom.

```bash
python3 checks/check_numbers.py
```

It reads files and writes nothing. It:

- checks every data file, photo and site page against the published SHA-256 list (`data/CONTENTS.sha256`);
- runs the five scripts we published with the data (`data/*.py`), which rebuild the public CSV files from the logs byte for byte;
- recomputes every median, difference, percentage, range and pair count again with its own code, straight from the raw logs, and compares each one with the number printed on the site pages;
- recomputes the figures in the page text (for example "a median of 2.51 s").

The last line says `PASS` or `FAIL`. Expected result for this pack:

```
PASS: 58 table rows on 2 pages and 5 text figures agree with the raw logs. 0 problems.
```

To check the live site instead of the saved pages, save https://forthtap.com/benchmark/method from your browser as `method.html` and pass it in: `python3 checks/check_numbers.py --html method.html`. The results page https://forthtap.com/benchmark/ works the same way. To confirm this pack matches the data zip on the site: `--zip forthtap-data-2026-12-20.zip`.

What the logs are: `data/ATTEMPTS.jsonl` holds all 183 attempts of the primary test (51 calibration, 132 formal), each with its input events, pace, start and end values read twice, and the reset check. `synthetic: false` marks input that was really delivered to the screen. `data/quick-462.jsonl`, `data/rotation.json` and `data/tool-events.jsonl` hold the additional series. `data/followup-2026-12-22-pairs.csv` holds every slot of the 22 December follow-up (Q1a-360 and Q6b-S). Personal paths and screenshots were removed before publication. Each record keeps the SHA-256 of its private source log.

## 2. Repeat the test

**A new run is a new experiment.** On a different Mac, macOS, Lightroom Classic or ForthTap build the seconds may differ, while the routes stay the same. Date your run, record your versions in the form of `VERSIONS.md`, and report it as your own series.

**Use only a separate test catalog** with the 121 synthetic photos. Never point these tools at a personal catalog.

Steps:

1. **Dry run.** Builds the timing tools and simulates all 28 routes. Posts no input, needs no Lightroom and no permissions. Needs the Xcode command line tools.

   ```bash
   python3 checks/dry_run.py
   ```

   Expected last line: `PASS: 28 routes simulated, every log marked synthetic=true. No input was posted.`

2. **Set up the test catalog:** `repeat/CATALOG-SETUP.md`.
3. **Give your agent the prompt:** `repeat/AGENT-PROMPT-EN.md`. Part A checks the numbers. Part B, only on your explicit request, plans and runs a new measurement.

What is in the folders:

| Folder | Contents |
|---|---|
| `checks/` | `check_numbers.py` (part 1) and `dry_run.py` (part 2) |
| `data/` | Published data and scripts, byte-identical to `forthtap-data-2026-12-20.zip` on the site (photos are in `fixtures/`) |
| `site-snapshot/` | The two study pages as published |
| `fixtures/` | The 121 synthetic test photos and `generate.py`, which makes equivalent ones |
| `routes/` | The exact start points, end points and keys of every route, in screen points |
| `tools/codex/` | The input and timing tools (Swift and Python) and their simulation tests |
| `tools/dot/` | The scenario scripts the agent ran, for inspection |
| `tools/PROVENANCE.csv` | SHA-256 of each tool file as used in the lab, as exported, and as in this pack, with what changed (only folder paths and one time zone) |
| `observer/` | The read-only Lightroom plug-in that reads Develop values for the scripts |
| `repeat/` | Agent prompt and catalog setup |

What is not included, and what a new run must supply itself:

- Lightroom Classic, macOS and the ForthTap app. See `VERSIONS.md`; we keep the tested build and reviewers can ask for it.
- The original catalog, screenshots and screen-region templates.
- A few lab helpers the scenario scripts in `tools/dot/` expect (a manifest of the built tools, a neutral-input check and a restore plan). Your agent writes its own equivalents. The scenario scripts also assume our folder layout under `tools/`; adapt them to yours. Their approval checks look for lines in our internal lab notes, which are not included; those lines are quoted here in English.

## 3. Versions

`VERSIONS.md` lists the exact builds: ForthTap 0.9.468 test build with plug-in 0.9.468.1 and commit `9a48d6b`, Lightroom Classic 16.0, macOS 27.0.1, the Mac model and the 1280 × 800 point workspace. It also gives the public release ForthTap 0.9.473 of 23 December 2026, with its download link and hashes. We have not repeated the timings on that release.

## Limits

The medians describe these scripted inputs on these builds. They do not measure a person's editing time, accuracy, or a whole shoot. A sample of ten pairs per condition gives no statistical confidence bound; the ranges show the lowest and highest included values.

## Licence

Code is under the MIT License (`LICENSE`). Data, routes, the synthetic photos and documents are under CC BY 4.0. `NOTICE.md` lists which file falls under which, and covers trademarks.
