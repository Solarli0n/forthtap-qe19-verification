# Test catalog setup

Use a separate test catalog only. The observer plug-in refuses to work in any catalog except `Verification-QA.lrcat` holding exactly the 121 synthetic photos, so a personal catalog cannot be measured by mistake. Do not rely on that alone: close your own catalogs first.

The tools expect this folder in your home folder:

```
~/ForthTap-QE-Lab/
  fixtures/   Bulk-000.jpg … Bulk-120.jpg
  catalog/    Verification-QA.lrcat   (plus the request/response files the observer writes)
```

## 1. Photos

Copy the 121 JPEGs from `fixtures/` in this pack to `~/ForthTap-QE-Lab/fixtures/`. Check them against the published hashes (run from the pack root):

```bash
mkdir -p ~/ForthTap-QE-Lab/fixtures && cp fixtures/Bulk-*.jpg ~/ForthTap-QE-Lab/fixtures/
```

```bash
grep '  fixtures/' data/CONTENTS.sha256 | (cd ~/ForthTap-QE-Lab && shasum -a 256 -c -) | grep -vc ': OK$'
```

The second command must print `0`. If you made your own photos with `fixtures/generate.py`, record their `fixtures.sha256` with your results instead: they are equivalent, not identical.

## 2. Catalog

1. In Lightroom Classic choose File → New Catalog and create `~/ForthTap-QE-Lab/catalog/Verification-QA.lrcat`.
2. Import the 121 photos with **Add** (not Copy or Move), so they stay in `~/ForthTap-QE-Lab/fixtures/`. No import preset, no Develop settings, no keywords.
3. Quit Lightroom and keep a copy of the closed `catalog` folder as a backup. Restore from it between series if anything is in doubt.

## 3. Observer plug-in

The observer reads Develop values and answers the timing scripts. It never changes a setting.

1. File → Plug-in Manager → Add → choose `observer/QARead.lrplugin` from this pack.
2. Start it with File → Plug-in Extras → Start ForthTap Quick Edit Observer. It stops by itself after 30 minutes.

## 4. Screen and layout

- The original used the built-in Retina display at 2560 × 1600 pixels with a workspace of 1280 × 800 points. Record your own scaling.
- Lightroom in Develop, right panel open, Basic panel as each condition requires (open for the "a" conditions, collapsed for Q1b, Q2b and Q3b).
- The coordinates in `routes/` fit the original layout. Measure yours before any live run. If they differ, make new route files and treat the run as a new series.

## 5. Per condition

| Conditions | Photo | Start |
|---|---|---|
| Q1a, Q1b (Exposure) | Bulk-000 only | Exposure 0 |
| Q2a, Q2b (Temperature) | Bulk-000 only | Temperature offset 0 |
| Q3a, Q3b (Tint) | Bulk-000 only | Tint 0 |
| Q5a, Q5b (Mask exposure) | Bulk-009 only, one brush mask | Mask exposure 0 |
| Q6a, Q6b (Brush size) | Bulk-009 only, one brush mask | Brush size 20 |

## 6. ForthTap and the native route

- Where the app must be: the input tool only accepts input reports from a ForthTap process started from `~/ForthTap-QE-Lab/build/local/ForthTap.app` (see `Sources/Witness.swift` in each tool). Put the build under test there, with its commit hash in `~/ForthTap-QE-Lab/build/commit.txt`. If you use another folder, change the path in `Witness.swift`, rebuild and record the change.
- ForthTap side: the build under test with its plug-in enabled. Quick Edit keys in the original, by key position on a US layout: W for Exposure (key code 13), Q for Temperature and Tint (12), Z for brush size (6). Record your bindings.
- Lightroom side: quit ForthTap and disable its plug-in in Plug-in Manager. Confirm both twice before the block.

## 7. Permissions

The input tool posts keyboard and mouse events, so the app that runs it (for example Terminal) needs Accessibility access in System Settings → Privacy & Security. Grant it for the test only and remove it afterwards. Nobody should use the Mac during a timed block. Pressing Esc or holding a modifier key stops the tool.
