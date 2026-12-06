# YouTube OAuth 클라이언트 설정 (에이전트용 절차서)

PRO-POG-MAKER의 "YouTube 연결" 버튼이 쓰는 OAuth 클라이언트를 **한 번** 만드는 절차다.
사람이 Google Cloud Console을 만지지 않게, 에이전트가 브라우저를 조작해서 끝낸다.
사람이 하는 일은 그 순간에 한 줄로 요청한다: 구글 로그인, 2단계 인증, 약관 동의, 계정 선택.

- 앱을 쓰기만 하는 사용자는 이 절차가 필요 없다. 릴리스 빌드에 클라이언트가 들어 있고, 버튼 → 계정 선택 → 허용으로 끝난다.
- 이 절차가 필요한 사람: 직접 빌드하는 배포자(포크), 소스에서 실행하는 개발자. UI가 "YouTube 연결 준비 안 됨"을 보이면 이 절차다.

## 지켜야 할 것

- 비밀번호, 2단계 인증 코드는 받아 적지 않는다. 사람이 브라우저에 직접 입력한다.
- 클라이언트 ID·비밀값을 채팅, 보고, 이슈, 로그, 커밋에 쓰지 않는다. 파일과 Actions secret에만 넣는다.
- 스크린샷을 증거로 남길 때는 클라이언트 ID·비밀값을 가린다.

## 브라우저 조작 도구

이 PC에서 되는 것을 쓴다. 사람이 이미 로그인한 브라우저 프로필을 쓰면 로그인 단계가 줄어든다.
- Chrome 확장(claude-in-chrome), Chrome DevTools 원격 조작(superpowers-chrome), Orca 브라우저 또는 `orca computer`, projectops `pro-launch` / `pro-desktop-control`

## 절차

값은 한국어/영어 콘솔 화면 어느 쪽이든 같다. 메뉴 이름은 `영어 (한국어)`로 적었다.

1. **프로젝트 만들기**: https://console.cloud.google.com/projectcreate
   - 프로젝트 이름 `pro-pog-maker` → Create (만들기). 처음 쓰는 계정이면 약관 동의가 뜬다 → 사람에게 "약관에 동의를 눌러 주세요".
   - 로그인 화면이 뜨면 → 사람에게 "브라우저에서 구글 계정으로 로그인해 주세요(2단계 인증 포함)".
2. **YouTube Data API v3 사용**: https://console.cloud.google.com/apis/library/youtube.googleapis.com?project=<프로젝트 ID>
   - Enable (사용).
3. **OAuth 동의 화면(Google Auth Platform)**: https://console.cloud.google.com/auth/overview?project=<프로젝트 ID>
   - Get started (시작하기) → 앱 이름 `PRO-POG-MAKER`, 사용자 지원 이메일 = 소유자 계정 → 대상 External (외부) → 연락처 이메일 = 소유자 계정 → 정책 동의 → Create.
   - Audience (대상) → Test users (테스트 사용자) → Add users → 소유자 계정(업로드할 YouTube 채널의 구글 계정).
   - 게시 상태는 Testing (테스트)으로 둔다. 테스트 사용자만 연결할 수 있다. 다른 사람에게 배포하려면 Google 앱 인증이 필요하다(youtube.upload는 민감한 범위).
4. **OAuth 클라이언트 ID**: https://console.cloud.google.com/auth/clients/create?project=<프로젝트 ID>
   - Application type (애플리케이션 유형) = Desktop app (데스크톱 앱), 이름 `PRO-POG-MAKER desktop` → Create.
   - 만들어진 창에서 Download JSON (JSON 다운로드). 파일 내용은 `{"installed": {"client_id": ..., "client_secret": ...}}` 모양이다.
5. **저장 (개발 실행용)**: 다운로드한 파일을 사용자 설정 폴더로 옮긴다. 화면에 내용을 출력하지 않는다.
   - Windows: `%APPDATA%\pro-pog-maker\oauth_client.json` / macOS·Linux: `~/.config/pro-pog-maker/oauth_client.json`
   - 다운로드 폴더의 원본(`client_secret_*.json`)은 지운다.
6. **저장 (릴리스 빌드용)**: 저장소 Actions secret `YOUTUBE_OAUTH_CLIENT_JSON`에 파일 내용을 통째로 넣는다.
   - projectops: `python ~/.projectops/bin/projectops_cli.py github secrets set <owner> <repo> YOUTUBE_OAUTH_CLIENT_JSON --file <oauth_client.json 경로>`
   - gh: `gh secret set YOUTUBE_OAUTH_CLIENT_JSON < <경로>`
   - 릴리스 워크플로(`PROJECT-PYTHON-WINDOWS-EXE-RELEASE.yaml`)가 이 값을 exe의 `assets/client_secret_bundled.json`으로 넣는다(저장소에는 없음).
7. **확인**: `pro-pog-maker auth youtube --status` → `"ready": true`. 그다음 `pro-pog-maker auth youtube`(또는 UI 버튼, MCP `youtube_connect`)
   → 사람에게 "브라우저에서 YouTube 채널의 구글 계정을 고르고 '계속'과 '허용'을 눌러 주세요".
   테스트 모드 앱이라 "Google에서 확인하지 않은 앱" 경고가 뜬다 → "계속"을 누르면 된다.
   → `"connected": true`, `channel_title`에 채널 이름.

## 결과

- `oauth_client.json`(개발), Actions secret `YOUTUBE_OAUTH_CLIENT_JSON`(릴리스)
- 연결 후 토큰은 설정 폴더의 `token.json`, 채널 이름은 `youtube_account.json`에만 있다. 연결 해제는 UI "연결 해제" 또는 `auth youtube --disconnect`.
