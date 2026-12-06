# Security policy

## Supported versions

Only the latest release on the [Releases page](https://github.com/Cassiiopeia/pro-pog-maker/releases) gets security fixes.

## Reporting a vulnerability

Please **do not open a public issue** for a security problem.
Report it privately through GitHub: **Security → Report a vulnerability** on this repository
([direct link](https://github.com/Cassiiopeia/pro-pog-maker/security/advisories/new)).

Include what you found, how to reproduce it, and which version (`pro-pog-maker --version`) and platform you used.
You will get a first answer within 7 days. Once a fix is released, the advisory is published with credit to you unless you ask otherwise.

## What is in scope

- The desktop app, CLI and MCP server in this repository, and the Windows release zip.
- Handling of the YouTube OAuth token (`token.json` in the app's config folder): it must never be written to project files, logs or the repository.

Out of scope: vulnerabilities in ffmpeg, Qt or other bundled third-party components (report those upstream), and problems that need an attacker who already controls your computer.

---

**한국어:** 보안 문제는 공개 이슈 대신 이 저장소의 **Security → Report a vulnerability**(비공개 신고)로 알려 주세요. 7일 안에 답합니다. 최신 릴리스만 보안 수정을 받습니다.
