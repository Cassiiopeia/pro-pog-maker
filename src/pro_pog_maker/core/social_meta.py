"""Upload metadata (title, description, hashtags) for a short, written by an LLM the agent already has.

The app ships no LLM. `build_prompt` gives the agent a prompt built from the clip, style and song;
`parse_response` turns whatever the model answered into a clean {title, description, hashtags};
`fallback_metadata` is used when the answer is unusable, so upload fields are never empty.

Ported from harry0703/MoneyPrinterTurbo (MIT, Copyright (c) 2024 Harry), app/services/llm.py:
`_strip_code_fence`, `_extract_embedded_json`, `_clamp_text`, `_normalize_hashtags`, and the structure of
`build_social_metadata_prompt` / `_parse_social_metadata` / `_fallback_social_metadata`.
Title rules (at most 2 emojis, short hook) follow RayVentura/ShortGPT (MIT)
shortGPT/prompt_templates/yt_title_description.yaml. See THIRD_PARTY.md.
"""
from __future__ import annotations

import json
import re
import unicodedata

# YouTube Shorts: title max 100 chars; MoneyPrinterTurbo's spec uses 3 hashtags for youtube_shorts.
TITLE_MAX = 100
DESCRIPTION_MAX = 1000
HASHTAG_COUNT = 3
MAX_EMOJIS = 2
DEFAULT_HASHTAGS = ["#shorts", "#gaming", "#highlights"]

_EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F2FF]")


# Ported from harry0703/MoneyPrinterTurbo@0be6677 app/services/llm.py::_strip_code_fence (MIT)
def strip_code_fence(text: str) -> str:
    t = (text or "").strip()
    if t.startswith("```"):
        t = re.sub(r"^```[a-zA-Z0-9]*\s*", "", t)
        t = re.sub(r"\s*```$", "", t)
    return t.strip()


def _decode_at(decoder: json.JSONDecoder, text: str, index: int):
    """(value,) when a JSON value starts at `index`, else None (a stray brace in prose is normal)."""
    try:
        return (decoder.raw_decode(text[index:])[0],)
    except json.JSONDecodeError:
        return None


# Ported from harry0703/MoneyPrinterTurbo@0be6677 app/services/llm.py::_extract_embedded_json (MIT)
# Changes: the try/except moved into _decode_at.
def extract_embedded_json(text: str, opening: str = "{"):
    """Decode the first complete JSON value that starts with `opening`, ignoring prose around it."""
    decoder = json.JSONDecoder()
    for index, character in enumerate(text or ""):
        if character == opening:
            found = _decode_at(decoder, text, index)
            if found is not None:
                return found[0]
    raise ValueError("response contains no complete JSON value")


# Ported from harry0703/MoneyPrinterTurbo@0be6677 app/services/llm.py::_clamp_text (MIT)
def clamp_text(text, max_length: int) -> str:
    value = ("" if text is None else str(text)).strip()
    if max_length and len(value) > max_length:
        return value[:max_length].rstrip()
    return value


# Ported from harry0703/MoneyPrinterTurbo@0be6677 app/services/llm.py::_normalize_hashtags (MIT)
def normalize_hashtags(raw, count: int = HASHTAG_COUNT) -> list[str]:
    """'#a b, #c' or ['a b', '#c'] -> ['#ab', '#c'] style: one word per tag, deduplicated, at most `count`."""
    if isinstance(raw, str):
        candidates = re.split(r"[\s,，、;；#]+", raw)
    elif isinstance(raw, (list, tuple)):
        candidates = [str(entry) for entry in raw]
    else:
        candidates = []
    seen: set[str] = set()
    result: list[str] = []
    for item in candidates:
        characters = []
        can_attach_mark = False
        for character in item:
            if character in {"︎", "️", "⃣"}:
                can_attach_mark = False
            elif character.isalnum() or character == "_":
                characters.append(character)
                can_attach_mark = True
            elif can_attach_mark and unicodedata.category(character).startswith("M"):
                characters.append(character)
            else:
                can_attach_mark = False
        tag = "".join(characters)
        if not tag or tag.lower() in seen:
            continue
        seen.add(tag.lower())
        result.append(f"#{tag}")
        if count and len(result) >= count:
            break
    return result


def limit_emojis(text: str, max_emojis: int = MAX_EMOJIS) -> str:
    """Keep the first `max_emojis` emojis (ShortGPT title rule), drop the rest."""
    kept = 0

    def keep(m):
        nonlocal kept
        kept += 1
        return m.group(0) if kept <= max_emojis else ""

    return re.sub(r"\s{2,}", " ", _EMOJI_RE.sub(keep, text)).strip()


def clip_context(clip: dict, style: str, song: str = "", game_hint: str = "") -> str:
    """Facts the model may use; never invent kills or ranks that are not here."""
    kills = [e for e in clip.get("events", []) if e.get("type") == "KILL"]
    deaths = [e for e in clip.get("events", []) if e.get("type") == "DEATH"]
    lines = [
        f"Game: {clip.get('game') or game_hint or 'unknown'}",
        f"Kills in the clip: {len(kills)}" + (" (estimated from audio)" if any(k.get("estimated") for k in kills) else ""),
        f"Deaths before the kill: {len(deaths)}",
        f"GG trigger: {clip.get('trigger_title') or clip.get('trigger') or 'none'}",
        f"Edit style: {style} (A drop-sync single kill, B crisis then comeback, C multikill speed-ramp)",
    ]
    if song:
        lines.append(f"Music: {song}")
    return "\n".join(lines)


# Structure ported from harry0703/MoneyPrinterTurbo@0be6677 app/services/llm.py::build_social_metadata_prompt (MIT);
# rules for the title merged from RayVentura/ShortGPT yt_title_description.yaml (MIT).
def build_prompt(context: str, language: str = "ko", handle: str = "") -> str:
    lang = "Korean" if language.lower().startswith("ko") else language
    return f"""
# Role: Gaming Shorts Copywriter

## Goal
Write publishing metadata for a 9:16 gaming highlight short that will be posted on YouTube Shorts.

## Constraints
1. Respond ONLY with a single valid minified JSON object. No markdown, no code fences, no commentary.
2. The JSON must contain exactly these keys: "title", "description", "hashtags".
3. "title": a catchy hook for the first second, at most {TITLE_MAX} characters (aim for 10 words or fewer), at most {MAX_EMOJIS} emojis. Do not put hashtags in the title.
4. "description": 1-2 short sentences that end with a call to action, at most 240 characters. No hashtags here.
5. "hashtags": a JSON array of exactly {HASHTAG_COUNT} strings, each starting with "#", no spaces; the first one must be "#shorts".
6. Only use facts from the context below. Do not invent ranks, kill counts or player names.
7. Write "title" and "description" in {lang}.

## Output Example
{{"title":"...","description":"...","hashtags":["#shorts","#example","#gaming"]}}

## Context
{context}
{f"Channel: {handle}" if handle else ""}
""".strip()


# Ported from harry0703/MoneyPrinterTurbo@0be6677 app/services/llm.py::_parse_social_metadata (MIT)
# Changes: "caption" -> "description", emoji limit on the title, #shorts kept first.
def parse_response(response: str) -> dict:
    try:
        data = json.loads(strip_code_fence(response))
    except (json.JSONDecodeError, TypeError):
        data = extract_embedded_json(response or "", "{")
    if not isinstance(data, dict):
        raise ValueError("metadata response is not a JSON object")
    title = clamp_text(limit_emojis(str(data.get("title", ""))), TITLE_MAX)
    description = clamp_text(data.get("description", data.get("caption", "")), DESCRIPTION_MAX)
    tags = normalize_hashtags(data.get("hashtags", []), 0)
    tags = (["#shorts"] + [t for t in tags if t.lower() != "#shorts"])[:HASHTAG_COUNT]
    if not title and not description:
        raise ValueError("metadata response is missing both title and description")
    return {"title": title, "description": description, "hashtags": tags}


# Ported from harry0703/MoneyPrinterTurbo@0be6677 app/services/llm.py::_fallback_social_metadata (MIT)
# Changes: built from the app's own template title instead of the first script sentence.
def fallback_metadata(template_title: str, description: str, game: str = "") -> dict:
    tags = normalize_hashtags(DEFAULT_HASHTAGS[:2] + ([game.replace(" ", "")] if game else DEFAULT_HASHTAGS[2:]), HASHTAG_COUNT)
    return {"title": clamp_text(template_title, TITLE_MAX), "description": clamp_text(description, DESCRIPTION_MAX),
            "hashtags": tags}
