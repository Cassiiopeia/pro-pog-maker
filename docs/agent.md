# PRO-POG-MAKER agent harness

사람은 **중요한 결정**(음원·스타일·제목·공개 여부)과 **아주 간단한 보정**(볼륨·구간·길이)만 한다. 나머지는 에이전트(MCP/CLI)가 한다.
Humans decide and nudge; the agent does the rest. UI, CLI and MCP all call the same core API (`pro_pog_maker.core.api`) on **one project file**.

## 역할 분담 / Who does what

| 사람이 결정 (Human) | 에이전트가 자동 (Agent) |
|---|---|
| 클립 선택, 음원 선택(추천 중 고르기), 스타일 A/B/C | 클립 메타 분석, 구성/길이 추천, 제목 후보 생성 |
| 제목 최종 문구, 공개 범위(public) 승인 | 드랍 검출·싱크, 렌더, 미리보기, resync |
| 볼륨·구간 트림·길이·킬↔드랍 미세조정 (UI 슬라이더) | 업로드 요청 본문(제목·설명·태그) 작성, dry-run |
| 제안 수락/거절 | 제안(suggest), 요청 처리(get_pending_requests → complete_request) |

사람이 UI에서 바꾼 값은 자동으로 **잠금(🔒)** 된다. 에이전트의 `set_fields`/`resync`는 잠긴 경로를 덮어쓰지 않고 `skipped_locked`로 알려준다.

## 상태 파일 스키마 (`*.pogproject.json`)
`clip.path/anchor` · `trim.start/end`(원본 초) · `length_sec` · `style`(A|B|C) · `intro`(hook=1초 훅+되감기 | none=바로 본론) · `layout`(template|blur|crop) ·
`music.path/url/title/volume` · `sync.offset_ms/drop_index/drop_time` · `title.tag/text/hook/candidates` · `overlay.*`(enabled, channel_name, handle, logo_path) ·
`upload.*`(title, description, tags, privacy, publish_at, video_id) · `locks[]` · `analysis.*`(clip, music, timeline, style_reco; 계산값) ·
`outputs.render/preview` · `requests[]` · `suggestions[]` · `history[]`(undo) · `activity[]` · `revision`.
쓰기는 항상 원자적(tmp → rename). UI는 0.7초마다 파일 mtime을 보고 바뀌면 즉시 다시 그린다.

## MCP 도구 / CLI

설치: `claude mcp add pro-pog-maker -- <python> -m pro_pog_maker.agent.mcp_server` (exe 배포본은 `PRO-POG-MAKER.exe mcp`).
도구가 실패하면 결과가 `is_error`이고 본문에 이유가 온다(예: `PermissionError: music.volume is locked by the human`, `ValueError: limit must be between 1 and 300`). 도구 코드는 `agent/tools/<도메인>_tools.py`에 도메인별로 있고, 새 도구는 그 모듈의 `register_<도메인>_tools`에 `@tool`로 추가한다.

| MCP tool | CLI (`pro-pog-maker …`) | 설명 |
|---|---|---|
| scan_clips | `scan [folder] [--game --events-only]` | GG 클립 목록 + KILL/DEATH. 폴더를 안 주면 `clips_dir`, 그것도 없으면 SteelSeries GG Moments 저장 폴더(`moments_settings.captureDir`)를 찾아 `clips_dir`에 저장 |
| recommend_clips | `recommend-clips [folder] [--limit 10]` | 쇼츠감 순위(점수 0~100: 멀티킬 수·간격, DEATH→KILL 반전, 저체력 킬, 추정 이벤트 감점) + 이유 + 추천 스타일. UI 클립 목록의 "쇼츠감 높은 순"과 같은 점수 |
| create_project | `new <proj> --clip C [--music M]` | 프로젝트 생성 |
| get_project | `show <proj>` | 압축 상태 |
| set_fields | `set <proj> path=value… [--actor human]` | 경로 설정, 잠금 존중 |
| lock | `lock/unlock <proj> <path>` | 잠금 |
| analyze_clip / analyze_music | `analyze-clip` / `analyze-music` | 메타 / 비트·드랍 |
| analyze_track | `analyze-track <audio…>` | 프로젝트 없이 후보 곡 분석(tempo·드랍·kick_strength·shorts_fit). 여러 후보 비교용 |
| recommend_music | `recommend-music [--resolve]` | 차트 후보 (iTunes, YouTube API 키 선택, 로컬) |
| search_music | `search-music [--mood montage\|phonk\|kick\|trending\|korean] [--query q]` | 지금 흥하는 곡을 용도별(매드무비·킥 강한 곡·쇼츠 유행)로 검색(YouTube) |
| fetch_music | `fetch-music <url>` | yt-dlp 오디오 (개인 사용) |
| auto_edit | `auto <proj>` / `make <clip> --music M` | 한 번에 초안 |
| resync | `resync <proj> [--drop-index n]` | 현재(사람이 수정한) 상태 기준 드랍 싱크 재계산 |
| get_timeline | `timeline <proj>` | 세그먼트·킬↔드랍 오차 |
| suggest_titles / pick_title | `titles` / `pick-title <i>` | 제목 후보 |
| render | `render <proj> [--preview]` | 1080×1920 mp4 |
| undo / get_history | `undo [--id]` | 변경 되돌리기 |
| get_pending_requests / complete_request | `requests` / `complete-request <id>` | UI 요청 큐 |
| suggest | `suggest <proj> "text" --patch '{}'` | UI 제안 카드 |
| upload_short | `upload <proj> [--go --privacy --publish-at --yes-public]` | 기본 dry-run, 기본 private |
| youtube_status | `auth youtube --status` | 연결 준비(ready)·연결 여부·채널 이름 |
| youtube_connect | `auth youtube [--no-browser]` | 브라우저에서 계정 선택·허용(최대 5분 대기) |
| (UI 버튼) | `auth youtube --disconnect` | 연결 해제(토큰 폐기·삭제) |
| open_in_ui | `open-in-ui <proj> [--list-only]` | 실행 중인 창의 왼쪽 "쇼츠 프로젝트" 목록에 올리고 그 창에서 바로 연다. `ui_running=false`면 창 없음(목록에만 등록) |
| list_ui_projects | `ui-projects` | 창 목록에 있는 프로젝트, 창에 열린 프로젝트, 창 실행 여부 |
| ask_user | `ask "질문" [--option A --option B --no-text --project P --context "왜 묻는지"]` | 실행 중인 창에 질문 카드(선택지 버튼 + 자유 입력). 창이 없으면 `asked=false`, `ui_running=false` |
| get_answers / wait_answer | `answers [--id]` / `wait-answer <id> [--timeout 60]` | 답 받기. `get_answers`는 기다리지 않음, `wait_answer`는 최대 600초 대기(시간이 지나면 `pending` 그대로) |

## 협업 루프 예시
1. 사람: 클립 선택(UI 목록/드래그) → 에이전트: `create_project`, `recommend_music` → 사람이 곡 선택.
2. 에이전트: `fetch_music`(또는 사용자 파일) → `set_fields music.path` → `auto_edit` → UI에 초안이 뜸.
3. 사람: UI에서 볼륨 낮추기, 구간 좁히기(자동 🔒) → 요청창에 "지금 수정한 걸로 음악 다시 맞춰줘".
4. 에이전트: `get_pending_requests` → `resync`(잠긴 값 유지) → `complete_request` → UI 갱신. 필요하면 `suggest`.
5. 에이전트: `render` → 제목·설명 확정 → 사람 확인 후 `upload_short`(private → 사람이 public 승인).

## 실행 중인 창과 연결 / Running window
사람이 띄워 둔 창(`PRO-POG-MAKER.exe` 또는 `pro-pog-maker ui`)이 에이전트 작업을 바로 보여 준다. 새 창을 따로 띄우지 않는다.
- `create_project` 다음 `open_in_ui(project)`: 그 창의 왼쪽 목록에 올라가고 열린다. 이후 `auto_edit`·`render`·`set_fields` 결과는 열린 프로젝트 파일 감시로 실시간 반영된다.
- 창과 에이전트는 `%APPDATA%\pro-pog-maker\ui_link\`의 파일로 연결된다(`ui_state.json` 하트비트 2초, 6초 넘게 없으면 창 없음 · `projects.json` 목록 · `open_request.json` · `questions.json`).
- `PRO-POG-MAKER.exe <project.json>`은 그 프로젝트로 창을 연다.

## 사람에게 묻기 / Asking the human
모르면 추측하지 말고 `ask_user`로 묻는다. 다만 묻는 경우는 이것뿐이다.
- 곡·스타일·제목·공개 여부 같은 **중요 결정**
- 추천 근거가 약할 때(후보 점수가 비슷함, `estimated` 이벤트, 드랍 후보가 여럿)
- 사람이 잠근 값과 충돌할 때(`skipped_locked`, `kept_locked`)

그 외에는 추천안으로 진행하고 `suggest` 카드나 활동 로그로 알린다.
- 질문에는 `project`와 한 줄 `context`(무엇 때문에 묻는지)를 붙인다. 선택지는 2~4개, 자유 입력은 기본 허용.
- 답을 기다리는 동안 다른 작업을 계속하고, 필요할 때 `get_answers`/`wait_answer`로 받는다.
- 질문과 답은 프로젝트 활동 로그에 `[question]`, `[answer]`로 남는다.
- **창이 없으면**(`asked=false`) 에이전트 자신의 채팅 채널로 같은 질문을 한다.

## 업로드 설정
UI "YouTube 연결" 버튼(또는 `auth youtube`, MCP `youtube_connect`) → 브라우저에서 계정 선택·허용. 사용자가 만들 파일은 없다.
OAuth 클라이언트는 앱이 내장한다(릴리스 exe: 릴리스 워크플로가 Actions secret `YOUTUBE_OAUTH_CLIENT_JSON`을 `assets/client_secret_bundled.json`으로 넣음, 소스 실행: `%APPDATA%\pro-pog-maker\oauth_client.json`이 우선).
둘 다 없으면 UI가 "YouTube 연결 준비 안 됨"을 보이고, 에이전트가 `scripts/setup_youtube_oauth.md` 대로 만든다.
토큰은 같은 폴더 `token.json`에만 저장(저장소·프로젝트 파일·로그에 없음). public은 `--yes-public`/`confirm_public`이 있어야만 가능.

## LLM 제목 플러그인
`pro_pog_maker.core.recommend.register_title_provider(fn)`; `fn(clip_dict, style, preset) -> [{tag,text,hook}]`. 기본은 오프라인 템플릿.

업로드 제목·설명·해시태그는 에이전트 자신의 모델로 쓴다: `metadata_prompt`(클립 사실로 만든 프롬프트, 상태 변경 없음) → 모델 실행 → `apply_metadata(response)`. 코드펜스·앞뒤 설명이 섞인 답도 JSON을 찾아 쓰고, 쓸 수 없는 답이면 템플릿 제목으로 채운다. 사람이 잠근 upload 필드는 바꾸지 않는다.

## 음원 선택 팁
`recommend_music`(차트) + `search_music`(용도별 검색) 후보를 사람에게 보여주고, 후보마다 `fetch_music` → `analyze_track`으로 비교하고, 고른 곡을 `music.path`에 넣는다. 분석 결과의 `kick_strength`(킥 펀치감), `shorts_fit`, 드랍 위치로 최종 선택을 돕는다.
