"""Checks the OSS harvest ledger (docs/harvest/ledger.yml) and the probe's license gate.

The ledger is only useful if its rules hold: every candidate has a verified license,
scored totals add up, and no code is taken from a repo whose license forbids it.
"""

from __future__ import annotations

import importlib.util
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LEDGER = ROOT / "docs" / "harvest" / "ledger.yml"

_spec = importlib.util.spec_from_file_location("harvest_probe", ROOT / "tools" / "harvest" / "probe.py")
probe = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(probe)

DECISIONS = {"pip", "vendor", "port", "idea", "tool", "reject"}
CODE_DECISIONS = {"vendor", "port"}  # decisions that copy code into this repo
CRITERIA = ("fit", "maintenance", "deps", "windows", "quality", "tests", "extract")


def _load():
    yaml = pytest.importorskip("yaml")
    return yaml.safe_load(LEDGER.read_text(encoding="utf-8"))


def _candidates(ledger):
    for need in ledger["needs"]:
        for cand in need["candidates"]:
            yield need, cand


def _base_license(license_field: str) -> str:
    """'BSD-3-Clause (code) / CC-BY-NC-SA-4.0 (models)' -> 'BSD-3-Clause'."""
    return str(license_field).split(" ")[0]


def test_weights_cover_all_criteria():
    ledger = _load()
    assert set(ledger["weights"]) == set(CRITERIA)
    assert sum(w * 5 for w in ledger["weights"].values()) == 50


def test_every_need_has_enough_candidates_and_picks():
    ledger = _load()
    for need in ledger["needs"]:
        assert len(need["candidates"]) >= 3, need["need"]
        assert need["queries"], need["need"]
        repos = {c["repo"] for c in need["candidates"]}
        for pick in need["picks"]:
            assert pick in repos, f"pick {pick} is not a candidate of #{need['issue']}"
        assert need.get("harvest_issues"), f"#{need['issue']} picks have no harvest issue"


def test_candidate_fields():
    ledger = _load()
    for need, cand in _candidates(ledger):
        for key in ("repo", "url", "license", "decision", "why"):
            assert cand.get(key) not in (None, ""), f"{cand.get('repo')}: missing {key}"
        assert cand["decision"] in DECISIONS, cand["repo"]


def test_totals_match_weighted_scores():
    ledger = _load()
    weights = ledger["weights"]
    for _, cand in _candidates(ledger):
        scores = cand.get("scores")
        if not scores:
            continue
        assert set(scores) == set(CRITERIA), cand["repo"]
        assert all(0 <= v <= 5 for v in scores.values()), cand["repo"]
        expected = sum(scores[k] * weights[k] for k in CRITERIA)
        assert cand["total"] == expected, f"{cand['repo']}: total {cand['total']} != {expected}"


def test_license_gate_respected():
    """Code may be copied (vendor/port) only from MIT, BSD, Apache-2.0 or ISC sources."""
    ledger = _load()
    for _, cand in _candidates(ledger):
        verdict = probe.gate(_base_license(cand["license"]))
        if cand["decision"] in CODE_DECISIONS:
            assert verdict == probe.CODE, f"{cand['repo']} ({cand['license']}) cannot be {cand['decision']}"
        if cand["decision"] == "pip":
            assert verdict in (probe.CODE, probe.SIGNOFF), f"{cand['repo']} cannot be imported"
        if cand["license"] == "none":
            assert cand["decision"] in ("idea", "reject"), f"{cand['repo']} has no license"


def test_picks_are_used():
    ledger = _load()
    for need in ledger["needs"]:
        by_repo = {c["repo"]: c for c in need["candidates"]}
        for pick in need["picks"]:
            assert by_repo[pick]["decision"] in ("pip", "vendor", "port", "tool"), pick


@pytest.mark.parametrize(
    ("text", "spdx"),
    [
        ("MIT License\n\nPermission is hereby granted, free of charge, to any person", "MIT"),
        ("Apache License\n                           Version 2.0, January 2004", "Apache-2.0"),
        ("Redistribution and use in source and binary forms ... Neither the name of", "BSD-3-Clause"),
        ("Redistribution and use in source and binary forms, with or without", "BSD-2-Clause"),
        ("Permission to use, copy, modify, and/or distribute this software for any purpose", "ISC"),
        ("GNU AFFERO GENERAL PUBLIC LICENSE\nVersion 3", "AGPL-3.0"),
        ("GNU GENERAL PUBLIC LICENSE\n                       Version 3, 29 June 2007", "GPL-3.0"),
        ("This is free and unencumbered software released into the public domain.", "Unlicense"),
        ("PolyForm Noncommercial License 1.0.0", "PolyForm-Noncommercial-1.0.0"),
        ("Source code: BSD ... Neither the name of ... models: Attribution-NonCommercial-ShareAlike 4.0", "CC-BY-NC"),
        # Regressions found by probing the real ledger repos:
        (
            "GNU GENERAL PUBLIC LICENSE\n Version 3 ... 13. Use with the GNU Affero General Public License."
            " ... GNU Lesser General Public License",
            "GPL-3.0",
        ),
        ("Permission to use, copy, modify, and/or distribute this software for any\npurpose with or without fee", "ISC"),
        ("## ISC License\n\nCopyright (c) librosa development team.", "ISC"),
        ("GNU GENERAL PUBLIC LICENSE\n Version 2 ... for noncommercial distribution", "GPL-2.0"),
        ("free and unencumbered software released into the public domain ... commercial or non-commercial", "Unlicense"),
        (
            "License\n=======\nThe MIT License (MIT) - Code\n... Creative Commons Attribution 4.0 International - Images",
            "MIT",
        ),
        ("GNU GENERAL PUBLIC LICENSE\n Version 2, June 1991 ... GNU Lesser General Public License", "GPL-2.0"),
        ("", None),
        (None, None),
    ],
)
def test_classify_license_text(text, spdx):
    assert probe.classify_license_text(text) == spdx


def test_gate_verdicts():
    assert probe.gate("MIT") == probe.CODE
    assert probe.gate("ISC") == probe.CODE
    assert probe.gate("Unlicense") == probe.SIGNOFF
    assert probe.gate("GPL-3.0") == probe.TOOL
    assert probe.gate("AGPL-3.0") == probe.TOOL
    assert probe.gate(None) == probe.IDEA
    assert probe.gate("CC-BY-NC") == probe.IDEA
    assert probe.gate("PolyForm-Noncommercial-1.0.0") == probe.IDEA
