# PRO-POG-MAKER

**게임 클립 → 유행곡 비트드랍에 킬을 정확히 맞춘 9:16 쇼츠 (60초 이하, 목표 25~38초).** 사람은 결정과 간단한 보정만, 나머지는 에이전트(MCP/CLI)가 한다.

> **EN:** PRO-POG-MAKER turns SteelSeries GG Moments clips (any game clip works) into 1080x1920 Shorts where the kill lands exactly on the drop of a song you choose. A human + agent harness: one project file, shared by a PySide6 UI, a CLI and an MCP server. MIT licensed.

- Channel: https://www.youtube.com/@Cassiiopeia · License: [MIT](LICENSE) · 출처/Third-party: [THIRD_PARTY.md](THIRD_PARTY.md) · 에이전트 문서: [docs/agent.md](docs/agent.md)

![UI](docs/screenshots/ui_edit.png)

## 기능
- GG Moments 메타(`STEELSERIES_META*`)에서 KILL/DEATH/trigger를 읽음. 태그 없으면 오디오 피크로 하이라이트 추정.
- 음악 비트·드랍 검출(librosa), 킬을 드랍 비트에 정렬(오차 < 0.01s), 첫 1초 훅 → 되감기 → 3초 안에 첫 비트.
- 스타일 3종: **A 드랍싱크**, **B 위기→반전**(DEATH/low_health 앞세움), **C 스피드램프 POG**(슬로모·프리즈·줌펀치·비트 플래시).
- 레이아웃: 채널 템플릿(검정+제목+채널표기), 블러 배경, 꽉찬 크롭. 채널 오버레이 기본 `youtube.com/@Cassiiopeia` (설정에서 변경).
- 인트로 옵션: 훅 1초+되감기(기본) 또는 `intro=none`(바로 본론).
- 음원: 차트 추천 + 용도별 검색(`search-music`: 매드무비/킥/phonk/유행) + 분석 후 `kick_strength`·`shorts_fit`.
- 구성/길이/제목 추천(주장형 템플릿, 오프라인), 음원 추천(공개 차트 플러그인), YouTube 업로드(기본 private, dry-run).
- 잠금(🔒)·변경 이력·undo·요청 큐·제안 카드: 사람 보정은 에이전트 `resync`가 덮어쓰지 않음.

## 설치 / 사용
필수: Python 3.10+, **ffmpeg**(PATH 또는 `%APPDATA%\pro-pog-maker\config.json`의 `ffmpeg`).
```
pip install -e ".[all]"
pro-pog-maker ui                         # UI (클립 목록/드래그앤드롭, 음악 선택 → 자동 초안)
pro-pog-maker make 클립.mp4 --music 곡.mp3 --style B --out out.mp4   # 한 방에 렌더
pro-pog-maker demo-music demo.wav        # 합성 테스트 곡(저작권 없음)
```
Windows exe: `python scripts/build_exe.py --zip` → `dist/PRO-POG-MAKER/PRO-POG-MAKER.exe` (+ `dist/PRO-POG-MAKER-win64.zip`). 인자 없으면 UI, `PRO-POG-MAKER.exe mcp` 는 MCP 서버, `doctor` 는 사용할 ffmpeg·인코더 확인.
exe에는 **LGPL ffmpeg가 동봉**됩니다(`ffmpeg/` 폴더, LICENSE·소스 고지 포함) — 따로 설치할 필요 없음. 인코더는 libx264가 있으면 libx264, 없으면 libopenh264를 자동 사용(`config.json`의 `encoder`로 지정 가능).
음악은 **직접 고른 파일**을 쓰세요. 앱은 저작권 곡을 포함·자동 다운로드하지 않습니다(`fetch_music`은 사용자가 고른 URL 개인 사용용).

## 에이전트 연결 (MCP / CLI)
```
claude mcp add pro-pog-maker -- python -m pro_pog_maker.agent.mcp_server
mkdir -p ~/.claude/skills && cp -r skills/pro-pog-maker ~/.claude/skills/    # 스킬 설치
```
도구·CLI 표, 상태 스키마, 협업 루프: [docs/agent.md](docs/agent.md). 주요 도구: `create_project, recommend_music, auto_edit, set_fields, resync, render, open_in_ui, ask_user, get_pending_requests, suggest, upload_short`.

## 설정
`%APPDATA%\pro-pog-maker\config.json`(없어도 됨, 앱이 만듦): `clips_dir`(비어 있으면 SteelSeries GG Moments 저장 폴더를 자동으로 찾아 채움), `output_dir, fps, layout, overlay{channel_name,handle,logo_path}, recommend{region,youtube_api_key}`. 게임별 프리셋: `presets/*.json`(챔피언·역할·제목 템플릿) — 같은 폴더(사용자 설정 dir의 `presets/`)에 추가하면 다른 게임도 지원.

## 로드맵 / Known limits
- 음원 추천의 "추정 드랍·쇼츠 적합도"는 곡을 받은 뒤 분석해야 채워짐(차트 API는 오디오를 주지 않음). TikTok/Spotify 차트는 공개 API 부재로 미구현(플러그인 자리만).
- 킬 이후 영상이 짧은 클립은 슬로 리플레이로 채움. 비트가 불규칙한 곡은 드랍 후보를 UI에서 고르기.
- 게임 소리 믹싱, 자막, 다중 클립 합치기, 실제 YouTube 업로드 E2E(본인 OAuth 필요)는 후속.

---

<!-- AUTO-VERSION-SECTION: DO NOT EDIT MANUALLY -->
## Latest version : v0.1.0

[View the full version history](CHANGELOG.md)
