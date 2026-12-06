# PRO-POG-MAKER

SteelSeries GG clips into 9:16 shorts cut to the drop of a trending song. Python app with UI, CLI and MCP server.

## Rules

- All work is issue based. Branch name `YYYYMMDD_#<issue>_<title>`, cut from `develop`, PR back to `develop`.
- Branches: issue branch > `develop` > `main` (release PR, versioning, changelog) > `deploy` (promote PR, merge commit; created at the first deploy). A deploy push whose head commit has `[skip ci]` (main's README bot commit) starts no exe release: promote via the PR, or run `PROJECT-PYTHON-WINDOWS-EXE-RELEASE` on deploy with `dry_run=false`.
- Never commit to `main` or `develop` directly. Merging PRs is the owner's decision.
- Never commit secrets (OAuth client files, tokens, `.env`). The YouTube upload defaults to private.
- Evidence (screenshot, render, log) goes into the issue report, see `PROJECTOPS-SETUP-GUIDE.md`.
- Release automation lives in `.github/workflows/PROJECT-*`; `version.yml` holds the version.

## Coding rules

When writing or changing code, follow `docs/architecture/CONVENTIONS.md` and `docs/architecture/stacks/python.md`.
- Before creating something new, look for something similar. Read the model file of the same layer first
- UI, CLI and MCP go through `core/api.py`; they do not reach into `Project` internals or other modules for logic
- Comments state the current behavior, a reason the code cannot show, or the meaning of values, in the style the repo already uses. No issue numbers, history or conversation leftovers; those go in commits
- When you change logic, make the comment above it match the current behavior. Do not edit comments on code you did not touch
- Never add lines to `docs/architecture/rules/*.allow` (frozen lists); `tests/architecture/` enforces the rules in CI
