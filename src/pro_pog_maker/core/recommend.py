"""Style recommendation + title/hook suggestions (offline, template based).

LLM plugin point: `register_title_provider(fn)`; fn(clip_dict, style, preset) -> list[dict] is
called first and its results are merged in front of the templates. See docs/agent.md.
"""
from __future__ import annotations

from typing import Callable

from ..config import preset_for_game
from .meta import ClipInfo
from .timeline import choose_anchor, find_danger

LEN_MIN, LEN_MAX = 25.0, 38.0       # owner channel: 25-38 s shorts got ~1.4x more views than 45-60 s
STYLE_NAMES = {"A": "드랍싱크", "B": "위기→반전", "C": "스피드램프 POG"}

_title_providers: list[Callable] = []


def register_title_provider(fn: Callable):
    _title_providers.append(fn)


def clip_pattern(clip: ClipInfo) -> dict:
    anchor, ainfo = choose_anchor(clip)
    n = ainfo.get("kills_in_cluster", 0)
    danger = find_danger(clip, anchor)
    return {
        "anchor": anchor, "kills": len(clip.kills), "cluster_kills": n,
        "death_before_kill": danger is not None, "low_health": clip.trigger == "low_health_kill",
        "multikill": n >= 2 or clip.trigger == "multikill", "estimated": any(e.estimated for e in clip.events),
    }


def recommend_style(clip: ClipInfo) -> dict:
    p = clip_pattern(clip)
    if p["death_before_kill"] or p["low_health"]:
        style = "B"
        why = ("DEATH 직후 KILL" if p["death_before_kill"] else "low_health_kill 트리거") + \
              " → 위기 슬로모 후 드랍에 역전 킬(B)이 가장 잘 맞음"
    elif p["multikill"] and p["cluster_kills"] >= 2:
        style = "C"
        why = f"{p['cluster_kills']}연속 처치 → 스피드램프·줌펀치·비트 플래시(C)로 몰아치기"
    else:
        style = "A"
        why = "단일 킬 → 빌드업 후 드랍에 킬(A) 기본형"
    return {"style": style, "name": STYLE_NAMES[style], "reason": why,
            "length_range": [LEN_MIN, LEN_MAX], "length_sec": 30.0, "pattern": p}


def _when_matches(when: str, p: dict) -> bool:
    return {
        "any": True, "kill1": p["cluster_kills"] <= 1 and not p["low_health"],
        "low_health": p["low_health"], "death_kill": p["death_before_kill"], "multikill": p["multikill"],
    }.get(when, True)


def suggest_titles(clip: ClipInfo, style: str | None = None, count: int = 5, overrides: dict | None = None) -> list[dict]:
    preset = preset_for_game(clip.game)
    p = clip_pattern(clip)
    style = style or recommend_style(clip)["style"]
    champ = (overrides or {}).get("champion") or preset.get("champion") or ""
    role = (overrides or {}).get("role") or preset.get("role") or ""
    who = f"{champ} {role}".strip() or (clip.game or "게임")
    fmt = {"champion": champ or "내 챔프", "champion_short": (champ[:2] if champ else "내 챔프"),
           "role": role or "플레이", "who": who, "kills": p["cluster_kills"]}
    out: list[dict] = []
    for prov in _title_providers:
        try:
            out += prov(clip.to_dict(), style, preset) or []
        except Exception:
            pass
    templates = preset.get("title_templates", [])
    matched = [t for t in templates if t.get("when") != "any" and _when_matches(t["when"], p)]
    generic = [t for t in templates if t.get("when") == "any"]
    for t in matched + generic + [t for t in templates if t not in matched and t not in generic]:
        try:
            out.append({"tag": t["tag"].format(**fmt), "text": t["text"].format(**fmt), "hook": _hook(style, p)})
        except KeyError:
            continue
    seen, uniq = set(), []
    for t in out:
        key = (t["tag"], t["text"])
        if key not in seen:
            seen.add(key)
            uniq.append(t)
    return uniq[:count]


def _hook(style: str, p: dict) -> str:
    if style == "C":
        return {2: "더블!", 3: "트리플!", 4: "쿼드라!", 5: "펜타!"}.get(p["cluster_kills"], "POG")
    if style == "B":
        return "죽는 줄?"
    return ""


def default_description(title: dict, clip: ClipInfo, handle: str) -> tuple[str, list[str]]:
    base = f"{title.get('tag', '')} {title.get('text', '')}".strip()
    tags = ["shorts", "gaming"] + ([clip.game.replace(" ", "")] if clip.game else [])
    desc = f"{base}\n\n{handle}\n\n#shorts " + " ".join("#" + t for t in tags[1:])
    return desc, tags
