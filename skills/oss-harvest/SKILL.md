---
name: oss-harvest
description: Find, judge and bring in good open-source code for one feature of PRO-POG-MAKER. Defines the need, searches wide, gates on license, scores fit, picks how to take it (pip, vendor, port, idea), records the source and proves it with a test. Use for "find code for this", "is there a library for", "harvest", "가져올 코드 찾아", before writing any non-trivial feature from scratch.
---

# OSS harvest

Bringing in good code is a skill. Writing it yourself is the fallback, not the default.
But code you take becomes code you own: take only what fits, from sources you may use,
and leave a trail anyone can check.

Human reference: `docs/harvest/README.md` (gate table, scoring, ledger schema).
Ledger: `docs/harvest/ledger.yml`. Attribution: `THIRD_PARTY.md`. Probe: `tools/harvest/probe.py`.

## 1. Define the need (one issue, one feature unit)

Write one line per need into the ledger before searching:
- what it must do, input and output ("곡 → 비트·다운비트 타임스탬프 + 신뢰도")
- hard limits: Windows desktop, Python 3.12, offline-capable, no GPU required, exe size
- what "good enough" looks like (the test you will write in step 7)

Split big issues into needs. #3 is two needs: beat detection and trend source.

## 2. Search wide (do not stop at the first hit)

Run several query variants per need, English and Korean, and record them in `queries:`.
Sources, in this order:
1. GitHub search API: `search/repositories?q=<words>+language:python&sort=stars`, then the same without `language:` (ideas in other languages are fine)
2. GitHub topics (`topics/<word>`) and awesome lists (`awesome-<domain>`, `awesome-mcp-servers`)
3. PyPI (`pypi.org/pypi/<name>/json`: version, `requires_python`, license)
4. Papers with code / official docs samples (e.g. Qt for Python examples, Google API guides)
5. Web search for "<feature> python github" and the Korean phrasing

Vary the words: synonym (drop / chorus / climax / energy peak), the method (onset, MFCC cross-correlation, template matching), the product (shorts, montage, AMV, highlight).
Aim for 5+ candidates per need; the ledger test fails under 3.

## 3. License gate (before reading any code)

Run `python tools/harvest/probe.py owner/repo ...`. It reads the repo's own LICENSE file.
Do not trust a search result, README badge or the API guess alone.

| License in the LICENSE file | Verdict | What you may do |
|---|---|---|
| MIT, BSD-2/3-Clause, Apache-2.0, ISC | code | pip, vendor, port (keep the notice) |
| Unlicense, 0BSD, CC0 | owner sign-off | ask the owner first, then like code |
| GPL, AGPL, LGPL | separate process only | run it as its own program (subprocess), never import or copy |
| No LICENSE file, NonCommercial, PolyForm NC, CC-BY for code, unknown | idea only | read it, write our own code, copy nothing |

Watch for split licenses: code vs model weights (madmom models are CC-BY-NC-SA), code vs images (QDarkStyleSheet images CC-BY), code vs binaries (FFmpeg gpl builds).
The probe names the first license a file states and flags Creative Commons NC terms anywhere; when a file lists several licenses (PyInstaller COPYING.txt) or the README states the license and there is no file (tokland/youtube-upload), read it yourself and write the split into `license:`.
Ported code from Apache-2.0 needs the NOTICE text if the repo has a NOTICE file.

## 4. Score fit (only for candidates that passed the gate)

Each criterion 0-5, weighted, max 50:

| Criterion | Weight | 5 means |
|---|---|---|
| fit | 3 | does exactly our need |
| maintenance | 2 | commits this year, issues answered, many stars |
| deps | 1 | no new heavy dependency (torch, playwright, databases = low) |
| windows | 1 | pip install works on Windows, Python 3.12 |
| quality | 1 | readable, typed or clear, small functions |
| tests | 1 | has its own tests |
| extract | 1 | the part we want lifts out cleanly |

Get maintenance numbers from the probe (stars, last push). Read the actual files you plan to take: clone with `git clone --depth 1` into a new folder under `$env:TEMP` (never into the repo), note file and function names, delete the folder when done.

The score ranks candidates; it does not decide alone. Write the reason in `why:`. Example: moviepy scores 41 but loses to ffmpeg filter strings because it renders frames in Python.

## 5. Choose how to take it

| Way | When | How |
|---|---|---|
| pip | a maintained library does the whole job | add to pyproject; pin a lower bound; optional extra if heavy (torch) |
| vendor | whole files, library not on PyPI or abandoned | `third_party/<name>/` with the original LICENSE file next to it, unmodified header |
| port | a few functions | copy or adapt into our module, comment above: `# Ported from <repo>@<commit> <path>::<func> (<license>)` |
| idea | license forbids code, or code too entangled | write our own; credit in THIRD_PARTY.md "ideas" section |
| tool | GPL program we need | ship as a separate executable, call by subprocess, ship its license and source location |

Prefer, in order: pip > port > vendor. Never vendor a whole repo to use one function.

## 6. Record

1. `docs/harvest/ledger.yml`: every candidate, including rejects, with license, scores, total, decision, `take:` (files and functions), `why:`.
2. One GitHub issue per adopted harvest: title `harvest: <what> from <repo> → #<target issue>`, label `status: todo`, body with the comparison table, files/functions to take, license, integration plan, verification.
3. When the code actually lands: a `THIRD_PARTY.md` row (name, URL, license, commit, what, where in our tree), and the source comment from step 5.

## 7. Verify with a test

The harvest is done only when a test in `tests/` proves the taken code does our job on our data
(e.g. known beat grid of a synthetic click track, scene cuts of a generated test video).
`tests/test_harvest_ledger.py` keeps the ledger honest: totals add up, picks exist, no code decision on a gated license.

## Anti-patterns

- Taking the first search hit without 3+ alternatives.
- Trusting "MIT" in a search snippet: redianmarku/youtube-video-uploader was listed as MIT and has no LICENSE file.
- Taking a repo for one function and its whole dependency tree with it.
- Copying code without the source comment and THIRD_PARTY.md row.
- Leaving clones in the repo or in TEMP.
