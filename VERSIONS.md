# Versions used in QE19

Study dates: 18–20 December 2026. All primary measurements ran on one Mac.

## Primary Quick Edit test (Q1a–Q6b) and the additional 0.9.468 comparisons

| Item | Version |
|---|---|
| ForthTap app | 0.9.468, local test build (not a public release) |
| ForthTap plug-in | 0.9.468.1 (inside the app bundle) |
| Source commit | `9a48d6b13726928b6fa93bdffca3ae0011db68d9` |
| App executable SHA-256 | `01e5c8531a2bd8d3c57129f42e49dabfd14f14600e396d64778cbcd657b031bb` |
| Plug-in file tree SHA-256 | `35236284e0632fcae1f057d675c3dab4eba40d410c69646c15f24e56a741f365` (see `data/BUILD.json`) |
| Lightroom Classic | 16.0 |
| macOS | 27.0.1 (build 26A434) |
| Mac | MacBook Air (MacBookAir10,1), Apple M1, 8-core CPU, 7-core GPU, 8 GB memory |
| Display | Built-in Retina at 2560 × 1600 pixels |
| Workspace | 1280 × 800 points. All route coordinates are in these points. |
| Test catalog | `Verification-QA.lrcat`, 121 synthetic JPEGs of 600 × 420 pixels |
| Pointer speed | 180 pt/s ±2% on every segment and overall, steps up to 16 pt, final hold ≥ 100 ms |
| Input tool | `tools/codex/input180` (protocol `QE-Night-180-v1`), `mask393` (`QE-Mask393-180-v1`), `hidden180` (`QE-Hidden-180-v1`), `undo` |
| Observer plug-in | ForthTap Quick Edit Observer 0.5.2 (`observer/QARead.lrplugin`) |
| Installed ForthTap | The Mac's regular ForthTap 0.9.461 was not used for timing. Its installation was restored after the test. Plug-in tree SHA-256 of that stock module: `0ed72fed7193b65e962095d50ebda96b62fb4d7ad00e91697f1bc3a24f5243f9`. |

## Other series shown on the site

| Series | Build | Notes |
|---|---|---|
| Q5b pilot pairs, Q6b formal pairs | ForthTap 0.9.462, 260 pt/s | Executable SHA-256 `2071fa16d09fb5e93f76b5a53ff05709d797e7d74cc23ef3c849c8382599a34a` |
| Auto Sync retest (AS…) | ForthTap 0.9.461, 260 pt/s | We kept the installed 0.9.461 copy. Its executable hash (`27a356bd…d791`) was not confirmed against the historical run. |
| Copy, Selective Copy, Previous (S, A, SH, P1) and rotation Q4a | 18 December archive | The exact builds of these archived runs could not be established. |

## AI agents

| Agent | Model | Role |
|---|---|---|
| OpenAI Dot | default model; the exact model ID is not in the logs | managed the test catalog and ran the scenarios |
| OpenAI Codex | GPT-6.3 Astra (`gpt-6.3-astra`) | checked the method and the measurement logs |

The agents started the scripts. The scripts posted every input event and timed it on the Mac. AI response time is outside every timing.

## The tested ForthTap build is archived

We keep the exact app bundles used in the study, unchanged:

| Archive | SHA-256 of the zip |
|---|---|
| ForthTap-0.9.468.zip (app with plug-in) | `d0b8d6bd2a9eb9dda55ea6d8b91bb8fe8e245d9596863840509a0d46d1a644a5` |
| ForthTap-0.9.462.zip | `82020d1121282165eb340c0086da3d3ff002bafbeaf3a15d7d2ff4dd7ca50399` |
| ForthTap-0.9.461.zip | `682e090db117a8b5ac901a59a7970cbe4d94ca5a71fa59c78e6257e4f47deb13` |

The builds are not part of this pack. Reviewers who want to inspect or run the tested build can ask us for it. After unpacking, compare the app's executable hash with the one in the table above. Lightroom Classic and macOS are not ours to distribute; their versions are listed so you can compare your own setup.

## Why this matters

Builds, macOS and Lightroom change quickly. The numbers in `data/` stay checkable forever with `checks/check_numbers.py`. A new measurement on any other setup is a new, dated experiment: record your versions in the same form as this file.
