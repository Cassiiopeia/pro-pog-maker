"""OSS harvest probe: check a GitHub repo's facts before it enters the ledger.

Usage:
    python tools/harvest/probe.py owner/repo [owner/repo ...]

For each repo it prints stars, last push, archived flag and the license as read
from the repo's own LICENSE file (not the API's guess), plus the license gate
verdict from docs/harvest/README.md. Standard library only.

Set GITHUB_TOKEN to raise the API rate limit (60/h without a token). Without
metadata it still checks the LICENSE file through raw.githubusercontent.com,
which has no API limit.
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.request

LICENSE_FILES = ("LICENSE", "LICENSE.md", "LICENSE.txt", "LICENSE.rst", "COPYING", "COPYING.txt", "COPYING.md")

# Gate verdicts, see docs/harvest/README.md "License gate".
CODE = "code"  # may copy code (vendor or port) with attribution
SIGNOFF = "code-after-owner-signoff"  # public-domain style: owner approves first
TOOL = "separate-process-only"  # GPL/AGPL/LGPL: run as a separate program, never import or copy
IDEA = "idea-only"  # no license, noncommercial, CC-BY etc.: read for ideas, write our own code

ALLOWED = {"MIT", "BSD-2-Clause", "BSD-3-Clause", "Apache-2.0", "ISC"}
PUBLIC_DOMAIN = {"Unlicense", "0BSD", "CC0-1.0"}
COPYLEFT = {"GPL-2.0", "GPL-3.0", "AGPL-3.0", "LGPL-2.1", "LGPL-3.0"}

# Ordered: the first matching pattern wins, so specific texts come before generic ones.
_PATTERNS = (
    (r"GNU AFFERO GENERAL PUBLIC LICENSE", "AGPL-3.0"),
    (r"GNU LESSER GENERAL PUBLIC LICENSE", "LGPL-3.0"),
    (r"GNU GENERAL PUBLIC LICENSE\s+Version 3", "GPL-3.0"),
    (r"GNU GENERAL PUBLIC LICENSE\s+Version 2", "GPL-2.0"),
    (r"PolyForm Noncommercial", "PolyForm-Noncommercial-1.0.0"),
    (r"NonCommercial|Attribution-NonCommercial", "CC-BY-NC"),
    (r"Attribution 4\.0 International", "CC-BY-4.0"),
    (r"Apache License\s+Version 2\.0", "Apache-2.0"),
    (r"This is free and unencumbered software released into the public domain", "Unlicense"),
    (r"Permission is hereby granted, free of charge", "MIT"),
    (r"Permission to use, copy, modify, and(/or)? distribute this software for any purpose", "ISC"),
    (r"Neither the name of", "BSD-3-Clause"),
    (r"Redistribution and use in source and binary forms", "BSD-2-Clause"),
)


def classify_license_text(text: str | None) -> str | None:
    """Return an SPDX-like id for a LICENSE file's text, or None when no license is found."""
    if not text or not text.strip():
        return None
    for pattern, spdx in _PATTERNS:
        if re.search(pattern, text, flags=re.IGNORECASE):
            return spdx
    return "UNKNOWN"


def gate(spdx: str | None) -> str:
    """License gate verdict for an SPDX id (None means no license file)."""
    if spdx in ALLOWED:
        return CODE
    if spdx in PUBLIC_DOMAIN:
        return SIGNOFF
    if spdx in COPYLEFT:
        return TOOL
    return IDEA


def _get(url: str) -> tuple[int, bytes]:
    headers = {"User-Agent": "oss-harvest-probe"}
    token = os.environ.get("GITHUB_TOKEN")
    if token and url.startswith("https://api.github.com"):
        headers["Authorization"] = f"Bearer {token}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as err:
        return err.code, b""


def read_license(repo: str) -> tuple[str | None, str | None]:
    """Return (file name, text) of the repo's LICENSE file at HEAD, or (None, None)."""
    for name in LICENSE_FILES:
        status, body = _get(f"https://raw.githubusercontent.com/{repo}/HEAD/{name}")
        if status == 200:
            return name, body.decode("utf-8", "replace")
    return None, None


def probe(repo: str) -> dict:
    status, body = _get(f"https://api.github.com/repos/{repo}")
    meta = json.loads(body) if status == 200 else {}
    full = meta.get("full_name", repo)  # follows renames
    license_file, text = read_license(full)
    spdx = classify_license_text(text)
    return {
        "repo": full,
        "url": f"https://github.com/{full}",
        "stars": meta.get("stargazers_count"),
        "last_push": (meta.get("pushed_at") or "")[:10] or None,
        "archived": meta.get("archived"),
        "api_license": (meta.get("license") or {}).get("spdx_id"),
        "license_file": license_file,
        "license": spdx,
        "gate": gate(spdx),
        "metadata": "ok" if meta else f"unavailable (HTTP {status})",
    }


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    for repo in argv:
        print(json.dumps(probe(repo), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
