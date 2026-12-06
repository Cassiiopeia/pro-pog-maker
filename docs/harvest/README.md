# OSS harvest

좋은 오픈소스 코드를 찾아서, 쓸 수 있는지(라이선스) 거르고, 얼마나 맞는지 점수로 비교하고,
가장 가볍게 가져오는 방법을 고르고, 출처를 남기는 절차. 에이전트용 절차는 [`skills/oss-harvest/SKILL.md`](../../skills/oss-harvest/SKILL.md).

| 파일 | 역할 |
|---|---|
| `skills/oss-harvest/SKILL.md` | 에이전트가 따르는 7단계 절차 |
| `docs/harvest/ledger.yml` | 후보 장부: 후보, URL, 라이선스, 점수, 결정, 가져올 파일·함수, 대상 이슈 |
| `tools/harvest/probe.py` | 저장소의 실제 LICENSE 파일을 읽어 게이트 판정, 스타·최근 푸시 |
| `tests/test_harvest_ledger.py` | 장부 규칙 검사(CI) |
| `THIRD_PARTY.md` | 실제로 들어온 코드의 출처 장부 |

## 절차

```mermaid
flowchart LR
  A[필요 정의<br/>이슈의 기능 단위] --> B[넓은 검색<br/>GitHub·토픽·awesome·PyPI·문서 샘플<br/>한/영 키워드 변형]
  B --> C{라이선스 게이트<br/>probe.py}
  C -- MIT/BSD/Apache/ISC --> D[적합도 점수<br/>max 50]
  C -- GPL 계열 --> T[별도 프로세스 도구로만]
  C -- 없음/NC --> I[아이디어만]
  D --> E[가져오는 방식<br/>pip / port / vendor]
  E --> F[장부 + 수확 이슈]
  F --> G[구현 시 THIRD_PARTY.md<br/>+ 출처 주석]
  G --> H[테스트로 검증]
```

## 라이선스 게이트

| LICENSE 파일 | 판정 | 할 수 있는 것 |
|---|---|---|
| MIT, BSD-2/3-Clause, Apache-2.0, ISC | `code` | pip, 벤더링, 함수 이식(고지 유지) |
| Unlicense, 0BSD, CC0 | `code-after-owner-signoff` | 오너 승인 후 코드처럼 |
| GPL, AGPL, LGPL | `separate-process-only` | 별도 실행파일로만(subprocess). import·복사 금지 |
| 없음, NonCommercial, PolyForm NC, 코드에 CC-BY, 판별 불가 | `idea-only` | 읽고 우리 코드로 새로 작성 |

검색 결과·README 배지·API 추정 라이선스는 믿지 않는다. 저장소의 LICENSE 파일을 읽는다(`probe.py`).
코드와 모델/이미지/바이너리의 라이선스가 갈리는 경우를 따로 본다(madmom 모델 = CC-BY-NC-SA, FFmpeg gpl 빌드 = GPL).

## 적합도 점수

0~5점 × 가중치, 만점 50. `total`이 가중합과 다르면 테스트가 실패한다.

| 항목 | 가중치 | 5점 |
|---|---|---|
| fit 기능 일치 | 3 | 우리 필요를 그대로 한다 |
| maintenance 유지보수 | 2 | 올해 커밋, 이슈 응답, 스타 많음 |
| deps 의존성 무게 | 1 | 무거운 의존성(torch, playwright, DB) 없음 |
| windows 윈도우 호환 | 1 | Windows + Python 3.12에서 pip 설치 |
| quality 코드 품질 | 1 | 읽기 쉽고 함수가 작다 |
| tests 테스트 | 1 | 자체 테스트 있음 |
| extract 뽑아내기 | 1 | 필요한 부분만 깔끔히 떼어진다 |

점수는 순위를 매길 뿐 결정이 아니다. 결정 이유는 `why:`에 쓴다.

## 가져오는 방식

| 방식 | 언제 | 어떻게 |
|---|---|---|
| `pip` | 유지되는 라이브러리가 일을 다 한다 | pyproject 의존성. 무거우면 extra |
| `port` | 함수 몇 개 | 우리 모듈로 이식, 위에 `# Ported from <repo>@<commit> <path>::<func> (<license>)` |
| `vendor` | 파일 통째, PyPI에 없거나 멈춤 | `third_party/<name>/` + 원본 LICENSE |
| `idea` | 라이선스가 막거나 코드가 엉켜 있음 | 새로 작성, THIRD_PARTY.md ideas 절에 감사 표기 |
| `tool` | 필요한 GPL 프로그램 | 별도 실행파일 동봉, 라이선스·소스 위치 고지 |
| `reject` | 안 씀 | 이유만 남긴다 |

## 장부 스키마 (`ledger.yml`)

```yaml
needs:
  - issue: 3                 # 대상 기능 이슈
    need: "한 줄 필요"
    queries: ["검색어", ...]
    candidates:
      - repo: owner/name
        url: https://github.com/owner/name
        license: MIT         # LICENSE 파일 기준, 없으면 none
        stars: 512
        last_push: 2026-05-28
        scores: {fit: 5, maintenance: 4, deps: 1, windows: 4, quality: 5, tests: 3, extract: 4}
        total: 40
        decision: pip        # pip | vendor | port | idea | tool | reject
        take: ["파일::함수"]
        why: "고른/버린 이유"
    picks: [owner/name]
    harvest_issues: [14]     # 만든 수확 이슈
```

## 1차 수확 (2026-12-06)

앱 프로토타입(#12)이 이미 가져온 것은 장부의 `landed:`에 적었다(av-sync 비트 격자, beat-synced-edit `fit_filter`, MCP SDK, Google API 클라이언트, Apple RSS).

| 대상 | 1순위 | 방식 |
|---|---|---|
| #2 하이라이트 | PySceneDetect(BSD-3) 장면 변화 + librosa(ISC) 오디오 피크 + bbc/audio-offset-finder(Apache-2.0) 킬 사운드 매칭 | pip, pip, port |
| #3 비트/드랍 | librosa 기본 + devbret/av-sync(MIT, 이미 이식) 비트 격자 + CPJKU/beat_this(MIT, 가중치 포함) 다운비트 + beat-synced-edit(MIT) `find_top_segments` 드랍 | pip, pip extra, port |
| #3 트렌드 | ytmusicapi(MIT) `get_charts` + YouTube Data API mostPopular 음악 + 캐시 폴백 | pip |
| #4 렌더·효과 | beat-synced-edit(MIT) ffmpeg 필터 조각(9:16 맞춤, 줌 펀치, 플래시) | port |
| #5 MCP | 공식 MCP python-sdk(MIT) + vfx-mcp(MIT) 도구 모듈 구조 | pip, port |
| #6 UI | superqt(BSD-3) 범위 슬라이더 + Qt 공식 player 예제(BSD-3) + pyqtdarktheme-fork(MIT) | pip, port, pip |
| #7 제목 | MoneyPrinterTurbo(MIT) 소셜 메타 프롬프트·파서·폴백 + ShortGPT(MIT) 제목 규칙 | port |
| #8 업로드 | google-api-python-client(Apache-2.0) + Google 업로드 가이드 샘플(Apache-2.0) 재시도 루프 | pip, port |
| #10 패키징 | PyInstaller(도구) + BtbN FFmpeg gpl 빌드 ffmpeg/ffprobe 별도 실행파일 | tool |

가져오지 않는 것: madmom 모델(비상업), essentia(AGPL), montage-ai(PolyForm 비상업),
PyQt-Fluent-Widgets(GPL-3), vidcutter·lossless-cut(GPL, UX 아이디어만), tokland/youtube-upload(GPL-3),
LICENSE 없음(auto-gaming-montage-maker, ClipCutter 계열, AV-sync, Video_Editor_MCP, youtube/api-samples 저장소, redianmarku 업로더),
Spotify Viral 50(신규 앱 접근 불가), TikTok-Api(불안정). Apple RSS는 이미 앱에서 쓰지만 가끔 502/504라 ytmusicapi를 1순위로 제안.
