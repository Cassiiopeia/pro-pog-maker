# PRO-POG-MAKER

[![CI](https://github.com/Cassiiopeia/pro-pog-maker/actions/workflows/PROJECT-PYTHON-CI.yaml/badge.svg?branch=develop)](https://github.com/Cassiiopeia/pro-pog-maker/actions/workflows/PROJECT-PYTHON-CI.yaml)
[![Release](https://img.shields.io/github/v/release/Cassiiopeia/pro-pog-maker?sort=semver)](https://github.com/Cassiiopeia/pro-pog-maker/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)

**Game clip in, 9:16 Short out — with the kill landing exactly on the beat drop.**
게임 클립을 넣으면 유행곡 비트드랍에 킬이 정확히 떨어지는 9:16 쇼츠가 나옵니다.

<p align="center"><img src="docs/media/demo.gif" width="270" alt="Demo: a League of Legends multikill cut so the kills hit the drop (style C, speed-ramp)"></p>
<p align="center"><sub>Demo output, style C (speed-ramp POG), around the drop. The GIF is silent; the real output carries the song.</sub></p>

[English](#english) · [한국어](#한국어) · [Website](https://cassiiopeia.github.io/pro-pog-maker/) · [Download (Windows)](https://github.com/Cassiiopeia/pro-pog-maker/releases/latest) · [Agent guide](docs/agent.md) · [Contributing](CONTRIBUTING.md)

---

## English

PRO-POG-MAKER reads SteelSeries GG Moments clips (any game clip works), finds the kill, finds the drop of a song you pick, and renders a 1080×1920 Short where the two meet on the same frame. You make the decisions and small fixes in a desktop app; an agent (MCP server or CLI) can do the rest on the same project file.

### Quick start
- **Windows:** download `PRO-POG-MAKER-win64-vX.Y.Z.zip` from [Releases](https://github.com/Cassiiopeia/pro-pog-maker/releases/latest), unzip, run `PRO-POG-MAKER.exe`. ffmpeg is included.
- **From source** (Python 3.10+, ffmpeg on `PATH`):
```
pip install -e ".[all]"
pro-pog-maker ui                                            # desktop app: pick a clip and a song
pro-pog-maker make clip.mp4 --music song.mp3 --style B --out short.mp4   # one-shot render
pro-pog-maker demo-music demo.wav                           # copyright-free test track
```

### What it does
- Reads KILL/DEATH events and the trigger from GG Moments metadata; without tags it estimates the highlight from the audio.
- Detects beats and drops (librosa) and puts the anchor kill on the drop beat. Three styles: **A** drop sync, **B** near-death comeback, **C** speed-ramp POG.
- Suggests style, length (25–38 s works best) and titles; recommends trending songs; connects to YouTube with one button and uploads as **private** by default.
- Human edits are locked: agent re-syncs never overwrite them. History, undo, request queue and suggestion cards connect you and the agent.

### How it works
```
clip ──► kill times ──┐
                      ├──► timeline (hook ► rewind ► build-up ► DROP = kill ► tail) ──► ffmpeg ──► 1080×1920 mp4
song ──► beats, drops ┘
```
The planner lines the kill up with the drop to about one frame; `pytest tests/test_timeline.py` checks every style and offset (`kill_frame_error` under 0.02 s on a 128 bpm beat grid).

### Agents (MCP / CLI)
```
claude mcp add pro-pog-maker -- python -m pro_pog_maker.agent.mcp_server
```
Tool list, state schema and the collaboration loop: [docs/agent.md](docs/agent.md).

### Settings
`%APPDATA%\pro-pog-maker\config.json` (created by the app). The channel shown on the video comes from the YouTube channel you connect; until then no channel is drawn. Game presets live in `presets/*.json`.

### Limits
Chart APIs give no audio, so drop position and "shorts fit" appear after a song is downloaded and analysed. Game-sound mixing, subtitles and multi-clip edits are not there yet.

---

## 한국어

사람은 결정과 간단한 보정만, 나머지는 에이전트(MCP/CLI)가 같은 프로젝트 파일에서 합니다.

### 시작하기
- **Windows:** [Releases](https://github.com/Cassiiopeia/pro-pog-maker/releases/latest)에서 `PRO-POG-MAKER-win64-vX.Y.Z.zip`을 받아 풀고 `PRO-POG-MAKER.exe` 실행(ffmpeg 포함).
- **소스:** Python 3.10+, ffmpeg. 위 Quick start 명령과 같습니다. `doctor` 명령은 사용할 ffmpeg·인코더를 보여 줍니다.

![편집 화면](docs/screenshots/ui_edit.png)

### 기능
- GG Moments 메타(`STEELSERIES_META*`)에서 KILL/DEATH/trigger를 읽고, 태그가 없으면 오디오 피크로 하이라이트를 추정합니다.
- 비트·드랍 검출(librosa), 킬을 드랍 비트에 정렬(약 한 프레임, 테스트 기준 오차 0.02초 미만), 첫 1초 훅 → 되감기 → 3초 안에 첫 비트.
- 스타일 3종: **A 드랍싱크**, **B 위기→반전**, **C 스피드램프 POG**. 레이아웃: 채널 템플릿·블러 배경·꽉찬 크롭.
- 채널 표기는 연결한 YouTube 채널의 이름·@핸들을 자동으로 씁니다. 연결 전에는 채널 표기를 그리지 않습니다.
- 음원: 차트 추천 + 용도별 검색(매드무비/킥/phonk/유행), 분석 후 `kick_strength`·`shorts_fit`.
- 잠금·변경 이력·되돌리기·요청 큐·제안 카드·에이전트 질문 카드: 사람 보정은 에이전트가 덮어쓰지 않습니다.
- YouTube는 앱에서 버튼 한 번으로 연결하고, 업로드는 기본 비공개(private).

![에이전트 화면](docs/screenshots/ui_agent.png)

### 에이전트 연결
`claude mcp add pro-pog-maker -- python -m pro_pog_maker.agent.mcp_server`, 스킬: `cp -r skills/pro-pog-maker ~/.claude/skills/`. 자세한 표: [docs/agent.md](docs/agent.md).

### 음악과 라이선스
음악은 **직접 고른 파일**을 쓰세요. 앱은 저작권 곡을 포함하거나 자동으로 내려받지 않습니다(`fetch_music`은 사용자가 고른 URL을 개인 용도로). 코드는 MIT, 가져온 코드·폰트·아이콘 출처는 [THIRD_PARTY.md](THIRD_PARTY.md).

---

<!-- AUTO-VERSION-SECTION: DO NOT EDIT MANUALLY -->
## Latest version : v0.3.0 (2026-12-06)

[View the full version history](CHANGELOG.md)
