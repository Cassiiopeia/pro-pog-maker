# Third-party code

Every piece of outside code in this repository, and where it came from.
How code gets here: [`docs/harvest/README.md`](docs/harvest/README.md). Candidates and decisions: [`docs/harvest/ledger.yml`](docs/harvest/ledger.yml).

Rules:
- Ported functions carry a comment: `# Ported from <repo>@<commit> <path>::<func> (<license>)`.
- Vendored files live in `third_party/<name>/` next to the original LICENSE file.
- Separately shipped programs (GPL family) are called by subprocess only and ship their license and source location.

## Ported or vendored code

| Name | Source | License | Commit | What | Where in this repo |
|---|---|---|---|---|---|
| _none yet_ | | | | | |

## Dependencies (pip)

Listed in `pyproject.toml`; licenses are checked in the ledger before they are added.

## Separately shipped programs

| Name | Source | License | How it is used |
|---|---|---|---|
| _none yet_ | | | |

## Ideas (no code taken)

Projects we read and learned from without copying code. Thank you.

| Project | What we learned |
|---|---|
| _filled as harvests land_ | |
