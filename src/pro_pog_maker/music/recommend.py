"""Music recommendation: pluggable chart providers -> candidates (title, artist, YouTube URL, est. drop, shorts fit).

Providers (all public/offline-safe; keys optional):
  itunes       Apple/iTunes top songs RSS (no key)
  ytmusic      YouTube Music charts via ytmusicapi (MIT, sigma67/ytmusicapi; extra `trends`). Country charts
               work only where YouTube Music is free; elsewhere (e.g. KR, "only available to Premium members")
               it falls back to YouTube's public "Top 100 Songs Global" chart playlist.
  youtube_api  YouTube Data API v3 mostPopular, music category (needs config recommend.youtube_api_key)
  local        audio files in config music_dirs (no network)
Add your own with `register_provider(name, fn)`; fn(region, limit, cfg) -> list[dict(title, artist, url?)].
The app never ships or bundles copyrighted music: candidates are references; fetching is an explicit
user action (`fetch_music`, yt-dlp, personal use).
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Callable

import requests

from ..config import config_dir, load_config
from ..media import AUDIO_EXTENSIONS

UA = {"User-Agent": "pro-pog-maker/0.1"}
PROVIDERS: dict[str, Callable] = {}


def register_provider(name: str, fn: Callable):
    PROVIDERS[name] = fn


def _itunes(region: str, limit: int, cfg: dict) -> list[dict]:
    out = []
    # modern Apple RSS (marketing tools) first, legacy iTunes RSS as fallback
    for url in (f"https://rss.applemarketingtools.com/api/v2/{region}/music/most-played/{limit}/songs.json",
                f"https://itunes.apple.com/{region}/rss/topsongs/limit={limit}/json"):
        try:
            r = requests.get(url, headers=UA, timeout=10)
            if r.status_code != 200:
                continue
            j = r.json()
            if "feed" in j and "results" in j["feed"]:
                for i, s in enumerate(j["feed"]["results"], 1):
                    out.append({"title": s["name"], "artist": s["artistName"], "rank": i, "source": "itunes"})
            elif "feed" in j and "entry" in j["feed"]:
                for i, s in enumerate(j["feed"]["entry"], 1):
                    out.append({"title": s["im:name"]["label"], "artist": s["im:artist"]["label"], "rank": i,
                                "source": "itunes"})
            if out:
                return out
        except Exception:
            continue
    return out


def _youtube_api(region: str, limit: int, cfg: dict) -> list[dict]:
    key = (cfg.get("youtube_api_key") or "").strip()
    if not key:
        return []
    r = requests.get("https://www.googleapis.com/youtube/v3/videos", headers=UA, timeout=10, params={
        "part": "snippet", "chart": "mostPopular", "videoCategoryId": "10", "regionCode": region.upper(),
        "maxResults": min(limit, 50), "key": key})
    r.raise_for_status()
    out = []
    for i, it in enumerate(r.json().get("items", []), 1):
        out.append({"title": it["snippet"]["title"], "artist": it["snippet"]["channelTitle"], "rank": i,
                    "url": f"https://www.youtube.com/watch?v={it['id']}", "source": "youtube_api"})
    return out


def _local(region: str, limit: int, cfg: dict) -> list[dict]:
    out = []
    for d in load_config().get("music_dirs", []):
        for f in sorted(Path(d).glob("*")):
            if f.suffix.lower() in AUDIO_EXTENSIONS:
                out.append({"title": f.stem, "artist": "local", "rank": len(out) + 1, "path": str(f), "source": "local"})
    return out[:limit]


YT_GLOBAL_CHART_PLAYLIST = "PL4fGSI1pDJn6puJdseH2Rt9sMvt9E2M4i"   # YouTube Charts "Top 100 Songs Global"


def _yt_item(item: dict, rank: int, source: str) -> dict | None:
    title = item.get("title")
    if not title:
        return None
    artists = item.get("artists") or []
    out = {"title": title, "artist": ", ".join(a.get("name", "") for a in artists if a.get("name")) or "",
           "rank": rank, "source": source}
    if item.get("videoId"):
        out["url"] = f"https://www.youtube.com/watch?v={item['videoId']}"
    return out


def _ytmusic(region: str, limit: int, cfg: dict) -> list[dict]:
    from ytmusicapi import YTMusic   # optional extra `trends`; ImportError is reported as a provider error
    yt = YTMusic()
    try:
        charts = yt.get_charts(country=region.upper())
    except KeyError:
        charts = None   # region gate: the charts page has no shelves when YouTube Music needs Premium there
    items: list[dict] = []
    source = "ytmusic_charts"
    if charts:
        for key in ("songs", "videos"):
            block = charts.get(key)
            items = block.get("items", []) if isinstance(block, dict) else (block or [])
            if items:
                break
    if not items:
        items = yt.get_playlist(YT_GLOBAL_CHART_PLAYLIST, limit=limit).get("tracks", [])
        source = "ytmusic_global_playlist"
    out = [c for c in (_yt_item(it, i, source) for i, it in enumerate(items, 1)) if c]
    return out[:limit]


PROVIDERS.update({"itunes": _itunes, "ytmusic": _ytmusic, "youtube_api": _youtube_api, "local": _local})


def resolve_youtube(query: str) -> dict | None:
    """Find a YouTube URL for 'artist title' via yt-dlp search (no key)."""
    try:
        import yt_dlp
        with yt_dlp.YoutubeDL({"quiet": True, "skip_download": True, "extract_flat": True, "noplaylist": True}) as y:
            res = y.extract_info(f"ytsearch1:{query} audio", download=False)
        e = (res.get("entries") or [None])[0]
        if e:
            return {"url": e.get("url") or f"https://www.youtube.com/watch?v={e.get('id')}",
                    "duration": e.get("duration"), "yt_title": e.get("title")}
    except Exception:
        return None
    return None


# candidate fields before the audio is analysed (null, not a neutral-looking score)
NOT_ANALYSED = {"est_drop": None, "shorts_fit": None, "analyzed": False}


def shorts_fit(tempo: float | None, drop_strength: float | None, drop_time: float | None, kick: float | None = None) -> float:
    """0..1 heuristic: shorts like 100-150 bpm, a clear drop, and a drop early enough to start the short there."""
    if tempo is None:
        return 0.5
    bpm = tempo if tempo >= 90 else tempo * 2
    tempo_fit = max(0.0, 1 - abs(bpm - 128) / 60)
    drop_fit = drop_strength or 0.0
    pos_fit = 1.0 if drop_time and 8 <= drop_time <= 75 else 0.5
    kick_fit = 0.5 if kick is None else kick
    return round(0.25 * tempo_fit + 0.35 * drop_fit + 0.15 * pos_fit + 0.25 * kick_fit, 2)


def recommend_music(limit: int = 10, region: str | None = None, providers: list[str] | None = None,
                    resolve_urls: bool = False, mood: str | None = None) -> dict:
    cfg = load_config()["recommend"]
    region = region or cfg.get("region", "kr")
    names = providers or cfg.get("providers", ["itunes"])
    cands, errors = [], {}
    for n in names:
        fn = PROVIDERS.get(n)
        if not fn:
            errors[n] = "unknown provider"
            continue
        try:
            got = fn(region, limit, cfg)
            if not got:
                errors[n] = "no results (offline, or API key missing)"
            cands += [dict(c, _provider=n) for c in got]
        except Exception as e:  # network/provider failures must not break the agent loop
            errors[n] = f"{type(e).__name__}: {e}"
    # interleave providers by chart rank so every source shows up within `limit`
    order = {n: i for i, n in enumerate(names)}
    cands.sort(key=lambda c: (c.get("rank") or 999, order.get(c.get("_provider"), 99)))
    seen, uniq = set(), []
    for c in cands:
        c.pop("_provider", None)
        k = re.sub(r"\W+", "", f"{c['title']}{c['artist']}".lower())
        if k not in seen:
            seen.add(k)
            uniq.append(c)
    uniq = uniq[:limit]
    for c in uniq:
        if resolve_urls and not c.get("url") and not c.get("path"):
            r = resolve_youtube(f"{c['artist']} {c['title']}")
            if r:
                c.update(r)
        c.update(NOT_ANALYSED)
    cache = config_dir() / "recommend_cache.json"
    out = {"region": region, "providers": names, "candidates": uniq, "errors": errors, "cached": False,
           "hint": "shorts_fit/est_drop stay null until analysed: analyze_top=N, or fetch_music(url) + analyze_track."}
    if uniq:
        cache.write_text(json.dumps({"saved_at": time.strftime("%Y-%m-%d %H:%M:%S"), "region": region,
                                     "candidates": uniq}, ensure_ascii=False), encoding="utf-8")
    elif cache.exists():   # every provider failed (offline): last good list, marked as cached
        saved = _read_cache(cache)
        if saved["candidates"]:
            out.update(candidates=saved["candidates"][:limit], cached=True, cached_at=saved.get("saved_at"),
                       cached_region=saved.get("region"))
    return out


def _read_cache(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return {"candidates": [], "error": f"{type(e).__name__}: {e}"}
    if isinstance(data, list):   # cache written before #18
        return {"candidates": data, "saved_at": None, "region": None}
    return {"candidates": data.get("candidates", []), "saved_at": data.get("saved_at"), "region": data.get("region")}


def fetch_music(url: str, dest_dir: str | None = None) -> str:
    """Download audio from a URL with yt-dlp (personal use; the user chose the track)."""
    import yt_dlp
    d = Path(dest_dir) if dest_dir else config_dir() / "music_cache"
    d.mkdir(parents=True, exist_ok=True)
    # m4a first: it is in AUDIO_EXTENSIONS (UI music dialog, local provider); other containers still analyse via ffmpeg
    opts = {"format": "bestaudio[ext=m4a]/bestaudio/best", "outtmpl": str(d / "%(id)s.%(ext)s"), "quiet": True, "noprogress": True,
            "noplaylist": True}  # progress lines would corrupt the CLI's JSON on stdout
    with yt_dlp.YoutubeDL(opts) as y:
        info = y.extract_info(url, download=True)
        return y.prepare_filename(info)


# ---------- trend / purpose search (YouTube search via yt-dlp, no API key) ----------
MOODS = {
    "montage": ["league of legends montage music {year}", "gaming montage song drop {year}", "mad movie 매드무비 음악 {year}"],
    "phonk": ["phonk gaming montage {year}", "bass boosted phonk drop {year}"],
    "kick": ["hard kick drop edit audio {year}", "heavy bass drop gaming edit {year}"],
    "trending": ["trending shorts song {year}", "tiktok viral song {year}", "요즘 유행 노래 쇼츠 {year}"],
    "korean": ["요즘 유행하는 쇼츠 노래 {year}", "롤 매드무비 노래 {year}"],
}


def search_music(query: str = "", mood: str = "montage", limit: int = 10, region: str | None = None) -> dict:
    """Search what is popular right now for a purpose (mad movie / kick-heavy / trending shorts).

    Returns candidates with url, views, age, duration; rank = views per day (recency-weighted).
    Needs network + yt-dlp. Candidates are references: fetch_music downloads one the human picked,
    analyze_music then fills drop position / kick strength / shorts_fit.
    """
    import time
    try:
        import yt_dlp
    except ImportError:
        return {"candidates": [], "errors": {"yt_dlp": "not installed"}}
    year = time.strftime("%Y")
    queries = [query] if query else [q.format(year=year) for q in MOODS.get(mood, MOODS["montage"])]
    seen, out, errors = set(), [], {}
    opts = {"quiet": True, "skip_download": True, "extract_flat": True, "noplaylist": True}
    with yt_dlp.YoutubeDL(opts) as y:
        for q in queries:
            try:
                res = y.extract_info(f"ytsearch{max(limit, 8)}:{q}", download=False)
            except Exception as e:  # noqa: BLE001
                errors[q] = f"{type(e).__name__}: {e}"[:120]
                continue
            for e in res.get("entries") or []:
                vid = e.get("id")
                dur = e.get("duration") or 0
                if not vid or vid in seen or dur < 60 or dur > 600:     # skip shorts/loops and long mixes
                    continue
                seen.add(vid)
                views = e.get("view_count") or 0
                out.append({"title": e.get("title"), "artist": e.get("channel") or e.get("uploader"), "url": f"https://www.youtube.com/watch?v={vid}",
                            "duration": dur, "views": views, "query": q, "source": "youtube_search",
                            **NOT_ANALYSED})
    out.sort(key=lambda c: -(c["views"] or 0))
    return {"mood": mood, "queries": queries, "candidates": out[:limit], "errors": errors,
            "hint": "shorts_fit/est_drop stay null until analysed: analyze_top=N, or fetch_music(url) + analyze_track; "
                    "human picks one -> set music.path"}
