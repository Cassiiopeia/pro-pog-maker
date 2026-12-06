# Contributing to PRO-POG-MAKER

한국어 요약은 아래에 있습니다. / Korean summary below.

Thanks for helping. This guide takes you from a fresh clone to a merged pull request.

## 1. Set up

Requirements: Python 3.10+, [ffmpeg](https://ffmpeg.org/download.html) on `PATH`.

```bash
git clone https://github.com/Cassiiopeia/pro-pog-maker.git
cd pro-pog-maker
git checkout develop
python -m venv .venv
. .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -e ".[all,dev]"
```

No game clips or music are needed to try it: `pro-pog-maker demo-music demo.wav` writes a synthetic, copyright-free test track,
and the render smoke test builds a synthetic clip with ffmpeg.

## 2. Run the tests

```bash
pytest -q
```

CI runs the same command on every pull request to `develop` (`.github/workflows/PROJECT-PYTHON-CI.yaml`).
Tests that need ffmpeg or optional packages skip themselves when those are missing.

## 3. Find the right place

| You want to change | Look in |
|---|---|
| Clip metadata, folder scan, project state, the operations UI/CLI/MCP share | `src/pro_pog_maker/core/` (`api.py` is the shared entry point) |
| Beat and drop detection, music recommendation | `src/pro_pog_maker/music/` |
| ffmpeg render, layouts, overlays | `src/pro_pog_maker/render/` |
| Desktop UI (PySide6) | `src/pro_pog_maker/ui/` |
| MCP server, YouTube upload | `src/pro_pog_maker/agent/` |
| Support for another game | add `presets/<game>.json` (champion, role, title templates) |

UI, CLI and MCP must go through `core/api.py` so the three stay in step. Coding rules are in
[`docs/architecture/CONVENTIONS.md`](docs/architecture/CONVENTIONS.md) (added with #35), and the agent workflow in [`docs/agent.md`](docs/agent.md).

## 4. Branch, commit, pull request

1. Open or pick an issue first. All work is issue based.
2. Branch from `develop`: `YYYYMMDD_#<issue>_<short_title>` (for example `20261206_#32_Media_extensions_single_source`).
3. Commit message: `<issue title> : <type> : <what changed> <issue URL>`, type is one of `feat`, `fix`, `refactor`, `docs`, `chore`, `test`.
4. Open the pull request against `develop` (never `main`) with `Closes #<issue>` in the body, and show evidence: test output, a screenshot for UI changes, or a short render.
5. A maintainer merges. `main` only receives release pull requests from `develop`.

## 5. Things we will not merge

- Secrets of any kind: OAuth client files, `token*.json`, API keys, `.env`. They are git-ignored; keep it that way.
- Copyrighted music, game footage you do not own, or code copied from a project whose license is not MIT-compatible.
  Code adapted from other projects must be listed in [`THIRD_PARTY.md`](THIRD_PARTY.md) with its license.
- Changes that make YouTube uploads public by default. Uploads stay private unless a human confirms.

## 6. AI-assisted contributions

Agent-written pull requests are welcome. The same rules apply, plus:

- Say in the pull request that an agent wrote it (a `Co-Authored-By` line is enough).
- A human must have run the tests and looked at the diff. Do not open pull requests that nobody has read.
- Do not add lines to `docs/architecture/rules/*.allow`. Fix the code instead.

## Reporting bugs

Use the bug report form. Include the app version, OS, `ffmpeg -version`, how you ran it (UI, CLI, MCP or exe) and the error output.

---

## 한국어 요약

- 준비: Python 3.10+, ffmpeg, `develop` 브랜치에서 `pip install -e ".[all,dev]"`, 테스트는 `pytest -q`.
- 이슈 먼저 → `develop`에서 `YYYYMMDD_#이슈_제목` 브랜치 → 커밋 `<이슈 제목> : <type> : <내용> <이슈 URL>` → `develop` 대상 PR(`Closes #N`, 테스트·스크린샷 증거).
- UI·CLI·MCP는 `core/api.py`를 거친다. 다른 게임 지원은 `presets/<게임>.json` 추가.
- 비밀(OAuth 파일·토큰·키), 저작권 음원·영상, 라이선스가 맞지 않는 코드는 받지 않는다. 가져온 코드는 `THIRD_PARTY.md`에 적는다.
- 에이전트가 쓴 PR 환영. 단 PR에 밝히고, 사람이 테스트와 diff를 확인한 뒤 올린다.
