"""Single project state (JSON file) shared by UI, CLI and MCP.

Everything the UI can change is a dotted path in this document. Every mutation goes through
`Project.set()`; it records history (undo), bumps `revision`, and a human edit locks the path so
agents/auto-sync never overwrite it (unless the lock is released).
"""
from __future__ import annotations

import copy
import json
import os
import time
import uuid
from pathlib import Path

SCHEMA = 1

DEFAULT_STATE: dict = {
    "schema": SCHEMA,
    "name": "untitled",
    "revision": 0,
    "updated_at": "",
    "clip": {"path": "", "anchor": None},
    "trim": {"start": None, "end": None},          # source seconds; None = whole clip
    "length_sec": 30.0,
    "style": "A",                                  # A drop-sync | B crisis->reversal | C speed-ramp POG
    "intro": "hook",                               # hook (1s climax preview + rewind) | none (straight to the content)
    "layout": "template",                          # template | blur | crop
    "music": {"path": "", "url": "", "title": "", "volume": 0.9},
    "sync": {"offset_ms": 0.0, "drop_index": 0, "drop_time": None},
    "title": {"tag": "", "text": "", "hook": "", "candidates": []},
    "overlay": {"enabled": True},
    "upload": {"title": "", "description": "", "tags": ["shorts"], "privacy": "private", "publish_at": None,
               "video_id": None},
    "locks": [],
    "analysis": {"clip": None, "music": None, "timeline": None, "style_reco": None},
    "outputs": {"render": "", "preview": ""},
    "requests": [],        # human -> agent queue
    "suggestions": [],     # agent -> human cards
    "history": [],         # undoable changes
    "activity": [],        # log lines for the UI
}

# paths a caller may set through set()/set_many() (derived data is written via internal setters)
SETTABLE_ROOTS = {
    "name", "clip", "trim", "length_sec", "style", "layout", "intro", "music", "sync", "title", "overlay", "upload",
}
HISTORY_MAX = 300
ACTIVITY_MAX = 200


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _get(d: dict, path: str, default=None):
    cur = d
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return default
        cur = cur[part]
    return cur


def _set(d: dict, path: str, value):
    parts = path.split(".")
    cur = d
    for part in parts[:-1]:
        cur = cur.setdefault(part, {})
    cur[parts[-1]] = value


class LockedError(PermissionError):
    pass


class Project:
    def __init__(self, path: str | Path, data: dict):
        self.path = Path(path)
        self.data = data

    # ---------- IO ----------
    @classmethod
    def create(cls, path: str | Path, name: str | None = None, **fields) -> "Project":
        data = copy.deepcopy(DEFAULT_STATE)
        data["name"] = name or Path(path).stem.replace(".pogproject", "")
        p = cls(path, data)
        for k, v in fields.items():
            if v is not None:
                p.set(k, v, actor="system", record=False)
        p.save()
        return p

    @classmethod
    def load(cls, path: str | Path) -> "Project":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        data = copy.deepcopy(DEFAULT_STATE)
        _deep_update(data, raw)
        return cls(path, data)

    def save(self):
        self.data["updated_at"] = _now()
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)

    def reload(self):
        self.data = Project.load(self.path).data

    def mtime(self) -> float:
        try:
            return self.path.stat().st_mtime
        except OSError:
            return 0.0

    # ---------- state access ----------
    def get(self, path: str, default=None):
        return _get(self.data, path, default)

    def is_locked(self, path: str) -> bool:
        for lk in self.data["locks"]:
            if path == lk or path.startswith(lk + ".") or lk.startswith(path + "."):
                return True
        return False

    def lock(self, path: str):
        if path not in self.data["locks"]:
            self.data["locks"].append(path)

    def unlock(self, path: str):
        self.data["locks"] = [l for l in self.data["locks"] if not (l == path or l.startswith(path + "."))]

    def bump_revision(self):
        """Mark a change made outside set()/set_many() (locks, multi-step operations) so watchers reload."""
        self.data["revision"] += 1

    # ---------- mutation ----------
    def set(self, path: str, value, actor: str = "agent", record: bool = True, force: bool = False,
            summary: str | None = None) -> dict:
        """actor: human (locks the path) | agent | system | auto. Agents/auto cannot overwrite locked paths."""
        root = path.split(".")[0]
        if root not in SETTABLE_ROOTS:
            raise KeyError(f"path {path!r} is not settable (roots: {sorted(SETTABLE_ROOTS)})")
        if actor in ("agent", "auto") and self.is_locked(path) and not force:
            raise LockedError(f"{path} is locked by the human; ask them or unlock it")
        old = _get(self.data, path)
        if old == value:
            return {"path": path, "changed": False}
        _set(self.data, path, copy.deepcopy(value))
        if actor == "human":
            self.lock(path)
        if record:
            self._record(actor, {path: [old, value]}, summary or f"{path}: {_short(old)} -> {_short(value)}")
        self.data["revision"] += 1
        return {"path": path, "changed": True, "old": old, "new": value}

    def set_many(self, changes: dict, actor: str = "agent", summary: str | None = None, force: bool = False) -> dict:
        applied, skipped = {}, {}
        patch = {}
        for path, value in changes.items():
            try:
                old = _get(self.data, path)
                r = self.set(path, value, actor=actor, record=False, force=force)
                if r["changed"]:
                    applied[path] = value
                    patch[path] = [old, value]
            except LockedError as e:
                skipped[path] = str(e)
        if patch:
            self._record(actor, patch, summary or ", ".join(f"{p}={_short(v[1])}" for p, v in patch.items()))
        return {"applied": applied, "skipped_locked": skipped}

    def set_derived(self, path: str, value):
        """Write computed data (analysis.*, outputs.*, title.candidates) without history/locks."""
        _set(self.data, path, copy.deepcopy(value))
        self.data["revision"] += 1

    def _record(self, actor: str, patch: dict, summary: str):
        h = {"id": uuid.uuid4().hex[:8], "ts": _now(), "actor": actor, "summary": summary, "patch": patch,
             "undone": False}
        self.data["history"].append(h)
        del self.data["history"][:-HISTORY_MAX]
        self.log(f"[{actor}] {summary}")

    def log(self, line: str):
        self.data["activity"].append({"ts": _now(), "text": line})
        del self.data["activity"][:-ACTIVITY_MAX]

    def undo(self, history_id: str | None = None) -> dict:
        hist = self.data["history"]
        cand = [h for h in hist if not h["undone"]]
        if not cand:
            raise ValueError("nothing to undo")
        h = cand[-1] if history_id is None else next((x for x in hist if x["id"] == history_id), None)
        if h is None or h["undone"]:
            raise ValueError(f"history entry {history_id} not found or already undone")
        for path, (old, _new) in h["patch"].items():
            _set(self.data, path, copy.deepcopy(old))
        h["undone"] = True
        self.data["revision"] += 1
        self.log(f"[undo] {h['summary']}")
        return h

    # ---------- agent collaboration ----------
    def add_request(self, text: str, actor: str = "human") -> dict:
        r = {"id": uuid.uuid4().hex[:8], "ts": _now(), "text": text, "status": "pending", "result": "", "by": actor}
        self.data["requests"].append(r)
        self.data["revision"] += 1
        self.log(f"[request] {text}")
        return r

    def pending_requests(self) -> list[dict]:
        return [r for r in self.data["requests"] if r["status"] == "pending"]

    def complete_request(self, rid: str, result: str = "", status: str = "done") -> dict:
        r = next((x for x in self.data["requests"] if x["id"] == rid), None)
        if r is None:
            raise KeyError(f"request {rid} not found")
        r["status"], r["result"], r["done_ts"] = status, result, _now()
        self.data["revision"] += 1
        self.log(f"[request {status}] {r['text']} -> {result}")
        return r

    def add_suggestion(self, text: str, patch: dict | None = None, kind: str = "info") -> dict:
        s = {"id": uuid.uuid4().hex[:8], "ts": _now(), "text": text, "patch": patch or {}, "kind": kind,
             "status": "open"}
        self.data["suggestions"].append(s)
        self.data["revision"] += 1
        self.log(f"[suggest] {text}")
        return s

    def resolve_suggestion(self, sid: str, accept: bool) -> dict:
        s = next((x for x in self.data["suggestions"] if x["id"] == sid), None)
        if s is None or s["status"] != "open":
            raise KeyError(f"suggestion {sid} not found or already resolved")
        s["status"] = "accepted" if accept else "rejected"
        if accept and s["patch"]:
            self.set_many(s["patch"], actor="human", summary=f"accepted suggestion: {s['text']}", force=True)
        else:
            self.data["revision"] += 1
        self.log(f"[suggestion {s['status']}] {s['text']}")
        return s


def _short(v) -> str:
    s = json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v
    return s if len(s) <= 40 else s[:37] + "..."


def _deep_update(base: dict, over: dict):
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _deep_update(base[k], v)
        else:
            base[k] = v
