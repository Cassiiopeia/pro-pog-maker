# THIRD_PARTY — 가져온 코드·출처 / Third-party code & attribution

> 가져오는 절차: [`docs/harvest/README.md`](docs/harvest/README.md) · 후보·점수·결정 장부: [`docs/harvest/ledger.yml`](docs/harvest/ledger.yml) · 에이전트 절차: [`skills/oss-harvest/SKILL.md`](skills/oss-harvest/SKILL.md)
>
> 규칙 / Rules: 이식한 함수 위에 `# Ported from <repo>@<commit> <path>::<func> (<license>)` 주석 · 파일 벤더링은 `third_party/<name>/` + 원본 LICENSE · GPL 계열 프로그램은 별도 프로세스로만 · 새로 들어온 코드는 이 파일에 행 추가.


PRO-POG-MAKER is MIT. 아래 표시는 각 저장소를 `git clone --depth 1` 해서 **LICENSE 파일을 직접 열어 확인**한 결과입니다
(확인일 2026-12-06). / License files were opened and verified in the cloned repos on 2026-12-06.

## 코드를 가져온(수정 포함) 프로젝트 / Code adapted (MIT, Apache-2.0)

| Project | License / Copyright | What we took | Where in this repo |
|---|---|---|---|
| [devbret/av-sync](https://github.com/devbret/av-sync) | MIT — Copyright (c) 2025 Bret Bernhoft | `avsync/beats.py`: `superflux_onset_env`, `track_beats` (옥타브 폴딩 포함), `_complete_beat_grid` → 비트 격자 복원. 이름·타입 힌트만 정리하고 로직은 동일. / beat grid logic, lightly refactored | `src/pro_pog_maker/music/beats.py` (functions `superflux_onset_env`, `track_beats`, `complete_beat_grid`) |
| [ZiadAbdelkarim/beat-synced-edit](https://github.com/ZiadAbdelkarim/beat-synced-edit) | MIT — Copyright (c) 2026 Ziad Abdelkarim | `vertical_style.py` `fit_filter`: cover/contain 세로 맞춤 ffmpeg 필터 식, 그리고 "구간별 trim → concat → 음악 입히기"(`render_edit.py`)의 EDL 구조 아이디어. 필터 식을 우리 레이아웃(템플릿/블러/크롭)에 맞게 재작성. / ffmpeg cover-fit filter expression + EDL render structure | `src/pro_pog_maker/render/layout.py` (`fit_chain`), `render/ffmpeg_render.py` |
| [conneroisu/vfx-mcp](https://github.com/conneroisu/vfx-mcp) @1f52aff | MIT — Copyright (c) 2025 conneroisu | `src/vfx_mcp/tools/*`의 도메인별 `register_<domain>_tools(mcp)` 구조와 `core/server.py::create_mcp_server`, `core/validation.py`의 `validate_range`·`validate_file_path`. 서버는 mcp 2.x `MCPServer`로, 이름은 우리 규칙으로 바꿈. / per-domain tool registration + input validation helpers | `src/pro_pog_maker/agent/tools/*_tools.py`, `agent/mcp_server.py` (`create_mcp_server`), `agent/validation.py` |
| [Qt for Python multimedia player example](https://code.qt.io/cgit/pyside/pyside-setup.git/tree/examples/multimedia/player/player.py?h=6.8) (pyside-setup 6.8) | BSD-3-Clause (LicenseRef-Qt-Commercial OR BSD-3-Clause) — Copyright (C) 2022 The Qt Company Ltd. | `MainWindow._ensure_stopped`, `update_buttons`(재생 상태에 따른 재생·일시정지·정지 버튼 활성화), `_player_error`(오류를 상태줄로), 닫을 때 정지. 영상 출력은 QVideoWidget 대신 우리 QVideoSink 뷰를 유지 / playback-state buttons, error reporting | `src/pro_pog_maker/ui/preview.py` |
| [ZiadAbdelkarim/beat-synced-edit](https://github.com/ZiadAbdelkarim/beat-synced-edit) @48c09c9 | MIT — Copyright (c) 2026 Ziad Abdelkarim | `beat_map.py::find_top_segments`: 겹치지 않는 최고 에너지 구간 N개(슬라이딩 윈도 + 배제). 윈도 합을 numpy 벡터화, 결과 float. 드랍 검출기로는 기존 `detect_drops`보다 못해(#17 측정) 구간 순위와 "드랍 없음" 폴백에만 사용 | `src/pro_pog_maker/music/sections.py` (`find_top_segments`) |
| [ZiadAbdelkarim/beat-synced-edit](https://github.com/ZiadAbdelkarim/beat-synced-edit) @48c09c9 | MIT — Copyright (c) 2026 Ziad Abdelkarim | `flash_montage.py::item_filter`: "sway" 손떨림 드리프트(오버스캔 후 sin/cos로 도는 crop), 피사체 기준 펀치인 crop(`clip(iw*cx-ow/2,0,iw-ow)`). 사각 S 대신 직사각 창, 진폭을 창 너비에 비례, 강도 인자 추가 (#19) | `src/pro_pog_maker/render/effects.py` (`sway_chain`, `anchored_crop`) |
| [bbc/audio-offset-finder](https://github.com/bbc/audio-offset-finder) @6b8b12b | Apache-2.0 — Copyright (c) 2014-24 British Broadcasting Corporation (NOTICE 파일 없음) | `audio_offset_finder/audio_offset_finder.py`: `mfcc`, `std_mfcc` 그대로, `cross_correlation`은 "짧은 템플릿이 긴 클립 안에 있는" 절반만 남겨 `template_correlation`으로 변경. 최고점 1개 대신 표준점수 피크 전부를 이벤트로 (#15) | `src/pro_pog_maker/core/audio_match.py` (`mfcc`, `std_mfcc`, `template_correlation`, `find_template`) |
| [harry0703/MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo) @0be6677 | MIT — Copyright (c) 2024 Harry | `app/services/llm.py`: `_strip_code_fence`, `_extract_embedded_json`(try/except를 헬퍼로 분리), `_clamp_text`, `_normalize_hashtags` 그대로, `build_social_metadata_prompt`·`_parse_social_metadata`·`_fallback_social_metadata`는 구조를 따라 게임 클립용으로 변경(caption→description, #shorts 첫 태그, 템플릿 제목 폴백) | `src/pro_pog_maker/core/social_meta.py` |
| [RayVentura/ShortGPT](https://github.com/RayVentura/ShortGPT) | MIT | `shortGPT/prompt_templates/yt_title_description.yaml`의 제목 규칙(이모지 최대 2개, 짧은 훅)을 프롬프트 문구와 `limit_emojis`로 옮김 | `src/pro_pog_maker/core/social_meta.py` (`build_prompt`, `limit_emojis`) |
| [YouTube Data API 가이드 "Upload a Video"](https://developers.google.com/youtube/v3/guides/uploading_a_video) python 샘플 | Apache-2.0 (Google Developers 코드 샘플 라이선스) | `resumable_upload`: `next_chunk` 루프, 재시도 상태 코드(500/502/503/504)·연결 오류, `random()*2**retry` 백오프, 최대 10회. Python 3 예외로 바꾸고 성공한 청크 뒤 오류를 지우게 고침(원본은 남아 있어 이후 청크마다 잠듦) | `src/pro_pog_maker/agent/upload.py` (`resumable_upload`) |

## 아이디어만 참고(코드 복사 없음) / Ideas only, no code copied (MIT)

| Project | License | Used as reference for |
|---|---|---|
| [scherroman/mugen](https://github.com/scherroman/mugen) | MIT — Copyright (c) 2017 Roman Scher | 오디오 beats/onsets 이벤트 → 영상 컷 매핑이라는 구조 (`mugen/audio/Audio.py`의 `beats()`/`onsets()` 개념). 코드는 가져오지 않음. |
| [WintrCat/autoshorts](https://github.com/WintrCat/autoshorts) | MIT — Copyright (c) 2024 wintrcat | 쇼츠 파이프라인(소스→자막→렌더)의 단계 구성. TypeScript라 코드 재사용 불가, 구조만 참고. |
| [moritzef/AutoCutter](https://github.com/moritzef/AutoCutter) (Java) | MIT (LICENSE 확인) | 비트에 컷을 맞추는 자동 편집이라는 아이디어만. 코드 복사 없음. |

## 사용하지 않음 / Deliberately NOT used
라이선스가 없거나 MIT가 아닌 `auto-gaming-montage-maker`, `ClipCutter`, `synctest`, `content-ai`, `montage-ai`는 **코드를 보거나 복사하지 않았고**, 기능 아이디어(스타일 구성)도 오너 요구 문서에서만 가져왔습니다.

## UI 검토 결과 / UI sources considered
오너 요청("잘 만든 UI도 라이선스 확인 후 가져오기")에 따라 후보를 확인했으나 **UI 코드는 가져오지 않았습니다**. UI는 PySide6로 직접 작성(`src/pro_pog_maker/ui/app.py`).

| Candidate | License | Verdict |
|---|---|---|
| OpenCut (OpenCut-app/OpenCut) | MIT, TypeScript/Next.js | 웹 스택 — Python 데스크톱 앱에 이식 불가, 레이아웃(타임라인 스트립)만 참고 |
| editly (mifi/editly) | MIT, Node | 선언형 편집 API — 우리 프로젝트 JSON 구조 설계 참고 |
| moviepy (Zulko/moviepy) | MIT, Python | 라이브러리(UI 아님). ffmpeg 직접 호출이 더 빠르고 제어 쉬워 미채택 |
| LosslessCut (mifi/lossless-cut) | **GPL-2.0** | 복사 금지 — 미사용 |
| OpenShot / Shotcut / Kdenlive / Olive | GPL 계열 | 복사 금지 — 미사용 |

## 번들/런타임 의존성 / Bundled & runtime dependencies

| Component | License | Note |
|---|---|---|
| Black Han Sans (`assets/fonts/BlackHanSans-Regular.ttf`) | SIL OFL 1.1 | 제목 폰트. `assets/fonts/OFL-BlackHanSans.txt` 동봉 |
| Pretendard (`assets/fonts/Pretendard-Regular.otf`, `Pretendard-SemiBold.otf`) v1.3.9 | SIL OFL 1.1 — Copyright (c) 2021, Kil Hyung-jin | UI 기본 한글 폰트. `assets/fonts/OFL-Pretendard.txt` 동봉 |
| [Lucide](https://github.com/lucide-icons/lucide) icons (`lucide-static@1.88.0`, 25개 SVG) | ISC — Copyright (c) 2026 Lucide Icons and Contributors | 버튼·탭·잠금·재생·빈 상태·로딩·YouTube 연결 아이콘. 원본 SVG 그대로(주석 줄만 뺌), 색은 실행 시 테마 토큰으로. `assets/icons/LICENSE-lucide.txt` 동봉 — `ui/icons.py` |
| PySide6 / Qt | LGPL-3.0 | 동적 링크, exe는 onedir 배포(사용자가 Qt DLL 교체 가능). 미사용 Qt 모듈(Quick/Qml/Pdf/WebEngine 등)은 빌드에서 제외 |
| [superqt](https://github.com/pyapp-kit/superqt) (+ qtpy, MIT) | BSD-3-Clause | `QLabeledDoubleRangeSlider`(트림 시작/끝 두 손잡이 슬라이더), `superqt.utils.qthrottled`(드래그 중 타임라인 미리보기). pip 의존성(`ui` extra), 코드 복사 없음 — `ui/edit_panel.py` |
| [PyQtDarkTheme](https://github.com/5yutan5/PyQtDarkTheme) via `pyqtdarktheme-fork` (+ darkdetect, BSD-3-Clause) | MIT | `qdarktheme.setup_theme("dark", custom_colors={"primary": ...})` 한 줄로 앱 전체 다크 테마. 원본 PyPI 2.1.0은 Python<3.12라 같은 모듈명(`qdarktheme`)의 MIT 포크를 씀. 없으면 기존 QSS + Fusion 다크 팔레트로 폴백. 코드 복사 없음 — `ui/theme.py` |
| PyInstaller | GPL-2.0 + bootloader 예외 | 빌드 도구로만 사용, 결과 exe는 GPL 아님 |
| librosa (ISC), numpy / scipy (BSD-3), soundfile (BSD-3), Pillow (HPND) | permissive | |
| mcp (MIT), requests (Apache-2.0), google-api-python-client / google-auth-oauthlib (Apache-2.0), yt-dlp (Unlicense) | permissive | |
| ytmusicapi ([sigma67/ytmusicapi](https://github.com/sigma67/ytmusicapi), MIT) | permissive | 선택 extra `trends`: 트렌드 공급자 `ytmusic` (#18). 비공식 API, 실패 시 다른 공급자·캐시로 폴백 |
| scenedetect / PySceneDetect (BSD-3-Clause, [Breakthrough/PySceneDetect](https://github.com/Breakthrough/PySceneDetect)), opencv-python (Apache-2.0, 휠 안에 LGPL FFmpeg 포함) | permissive | 선택 extra `scenes`: 장면 전환 검출 `core/scenes.py` (#14). 없으면 ffmpeg scene 점수로 폴백 |
| beat-this ([CPJKU/beat_this](https://github.com/CPJKU/beat_this), MIT — code and published weights, README License 절), torch (BSD-3-Clause) | permissive | 선택 extra `beats`: 비트·다운비트 엔진 `music/analyze.py` (#16). 체크포인트 final0(77 MB)는 첫 사용 때 내려받음. 없으면 librosa 경로 |
| FFmpeg ([BtbN/FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds) `win64-lgpl-shared`) | **LGPL-3.0** (빌드 스크립트 MIT) | exe 배포본 `ffmpeg/` 폴더에 ffmpeg.exe·ffprobe.exe·DLL 동봉, 같은 폴더에 `LICENSE.txt`와 소스 위치를 적은 `FFMPEG-NOTICE.txt`. GPL 구성요소(libx264 등) 없는 빌드라 H.264 인코딩은 libopenh264(BSD)를 자동 사용. 별도 프로세스로만 호출하며 사용자가 다른 ffmpeg로 교체 가능(`config.json`의 `ffmpeg`). 앱 필터 그래프는 LGPL 필터만 사용(`tests/test_render_smoke.py` 검사). |

## 음악 / Music
이 저장소는 저작권 곡을 포함하지도 내려받지도 않습니다. 데모 렌더는 `music/synth.py`(numpy)로 만든 합성 비트를 씁니다.
유행곡은 사용자가 파일을 직접 주거나(권장) 사용자가 고른 URL을 개인 사용 목적으로 `fetch_music`(yt-dlp)이 가져옵니다.
