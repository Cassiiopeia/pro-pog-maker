from pro_pog_maker.core import api
from pro_pog_maker.core.meta import ClipInfo, Event
from pro_pog_maker.core.recommend import clip_score


def _clip(events, trigger="", date="2026-12-06 01:00:00", estimated=False):
    return ClipInfo(path=f"{date}.mp4", game="League of Legends", date=date, duration=59, trigger=trigger,
                    events=[Event(kind, t, estimated) for kind, t in events])


def test_tight_triple_kill_beats_reversal_beats_low_health_beats_single():
    triple = _clip([("KILL", 51), ("KILL", 53), ("KILL", 54)], "multikill")
    reversal = _clip([("DEATH", 52.5), ("KILL", 54.5)], "low_health_kill")
    low_health = _clip([("KILL", 54)], "low_health_kill")
    single = _clip([("KILL", 30)])
    scores = [clip_score(c)["score"] for c in (triple, reversal, low_health, single)]
    assert scores == sorted(scores, reverse=True) and len(set(scores)) == 4
    assert clip_score(triple) == {"score": 85, "reasons": ["3연속 처치 (3초 안)"]}
    assert "위기→반전" in clip_score(reversal)["reasons"][-1]


def test_loose_cluster_and_estimated_events_score_lower():
    tight = _clip([("KILL", 40), ("KILL", 42)])
    loose = _clip([("KILL", 40), ("KILL", 47)])
    estimated = _clip([("KILL", 40), ("KILL", 42)], estimated=True)
    assert clip_score(tight)["score"] > clip_score(loose)["score"]
    assert clip_score(estimated)["score"] == clip_score(tight)["score"] - 20


def test_rank_ties_prefer_more_kills_then_newer():
    older = _clip([("KILL", 51), ("KILL", 53)], date="2026-12-05 01:00:00")
    newer = _clip([("KILL", 51), ("KILL", 53)], date="2026-12-06 01:00:00")
    assert [c.date for c, _ in api.rank_clips([older, newer])] == [newer.date, older.date]


def test_recommend_clips_returns_ranked_rows(monkeypatch):
    clips = [_clip([("KILL", 30)]), _clip([("KILL", 51), ("KILL", 53), ("KILL", 54)], "multikill")]
    monkeypatch.setattr(api, "find_clips", lambda *a, **k: clips)
    rows = api.recommend_clips("anywhere", limit=1)
    assert len(rows) == 1 and rows[0]["score"] == 85 and rows[0]["style"] == "C" and rows[0]["reasons"]
