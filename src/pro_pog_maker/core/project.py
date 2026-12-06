"""Single project state (JSON file) shared by UI, CLI and MCP.

Everything the UI can change is a dotted path in this document. Every mutation goes through
`Project.set()`; it records history (undo), bumps `revision`, and a human edit locks the path so
agents/auto-sync never overwrite it (unless the lock is released).

UI, CLI and MCP each load, change and save the same file. `save()` is optimistic: when another process saved
since this one loaded (the disk `revision` moved), it reloads the disk state and replays only this process's
changes on top, so neither side's edits are lost. Agent writes to a path the human locked meanwhile are dropped
and listed in `Project.dropped`.
"""
from __future__ import annotations

import contextlib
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


LOCK_WAIT_SECONDS = 15.0
STALE_LOCK_SECONDS = 30.0


class Project:
    def __init__(self, path: str | Path, data: dict, base_revision: int | None = None):
        self.path = Path(path)
        self.data = data
        self._base_revision = base_revision      # disk revision this copy started from (None: not on disk yet)
        self._journal: list[tuple] = []          # this process's changes since load/save, replayed on conflict
        self._replaying = False
        self.dropped: list[str] = []             # agent changes skipped at save because the human locked the path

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
        raw = json.loads(_retry_while_busy(lambda: Path(path).read_text(encoding="utf-8")))
        data = copy.deepcopy(DEFAULT_STATE)
        _deep_update(data, raw)
        return cls(path, data, base_revision=data["revision"])

    def save(self):
        with _file_lock(self.path):
            if self.path.exists() and self._base_revision is not None:
                disk = Project.load(self.path)
                if disk.data["revision"] != self._base_revision:
                    self._rebase_onto(disk.data)
                    if not self._journal:
                        self._base_revision = self.data["revision"]
                        return
            self.data["updated_at"] = _now()
            tmp = self.path.with_suffix(self.path.suffix + ".tmp")
            tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
            _retry_while_busy(lambda: os.replace(tmp, self.path))
        self._base_revision = self.data["revision"]
        self._journal.clear()

    def reload(self):
        self.data = Project.load(self.path).data
        self._base_revision = self.data["revision"]
        self._journal.clear()

    def _rebase_onto(self, disk_data: dict):
        """Take the newer disk state and apply this process's changes again on top of it."""
        self.data = disk_data
        self._replaying = True
        try:
            for op in self._journal:
                self._apply(op)
        finally:
            self._replaying = False

    # ---------- journaled primitives (every write to self.data goes through these) ----------
    def _apply(self, op: tuple):
        kind = op[0]
        if kind == "put":
            _, path, value, is_guarded = op
            if self._replaying and is_guarded and self.is_locked(path):
                self.dropped.append(path)
                return
            _set(self.data, path, copy.deepcopy(value))
        elif kind == "append":
            _, key, item, limit = op
            self.data[key].append(copy.deepcopy(item))
            del self.data[key][:-limit]
        elif kind == "update":
            _, key, item_id, fields = op
            item = next((x for x in self.data[key] if x.get("id") == item_id), None)
            if item is not None:
                item.update(copy.deepcopy(fields))
        elif kind == "lock":
            if op[1] not in self.data["locks"]:
                self.data["locks"].append(op[1])
        elif kind == "unlock":
            path = op[1]
            self.data["locks"] = [l for l in self.data["locks"] if not (l == path or l.startswith(path + "."))]
        elif kind == "revision":
            self.data["revision"] += 1
        if not self._replaying:
            self._journal.append(op)

    def _bump(self):
        self._apply(("revision",))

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
        self._apply(("lock", path))

    def unlock(self, path: str):
        self._apply(("unlock", path))

    def bump_revision(self):
        """Mark a change made outside set()/set_many() (locks, multi-step operations) so watchers reload."""
        self._bump()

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
        self._apply(("put", path, value, actor in ("agent", "auto") and not force))
        if actor == "human":
            self.lock(path)
        if record:
            self._record(actor, {path: [old, value]}, summary or f"{path}: {_short(old)} -> {_short(value)}")
        self._bump()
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
        self._apply(("put", path, value, False))
        self._bump()

    def _record(self, actor: str, patch: dict, summary: str):
        h = {"id": uuid.uuid4().hex[:8], "ts": _now(), "actor": actor, "summary": summary, "patch": patch,
             "undone": False}
        self._apply(("append", "history", h, HISTORY_MAX))
        self.log(f"[{actor}] {summary}")

    def log(self, line: str):
        self._apply(("append", "activity", {"ts": _now(), "text": line}, ACTIVITY_MAX))

    def undo(self, history_id: str | None = None) -> dict:
        hist = self.data["history"]
        cand = [h for h in hist if not h["undone"]]
        if not cand:
            raise ValueError("nothing to undo")
        h = cand[-1] if history_id is None else next((x for x in hist if x["id"] == history_id), None)
        if h is None or h["undone"]:
            raise ValueError(f"history entry {history_id} not found or already undone")
        for path, (old, _new) in h["patch"].items():
            self._apply(("put", path, old, False))
        self._apply(("update", "history", h["id"], {"undone": True}))
        self._bump()
        self.log(f"[undo] {h['summary']}")
        return next(x for x in self.data["history"] if x["id"] == h["id"])

    # ---------- agent collaboration ----------
    def add_request(self, text: str, actor: str = "human") -> dict:
        r = {"id": uuid.uuid4().hex[:8], "ts": _now(), "text": text, "status": "pending", "result": "", "by": actor}
        self._apply(("append", "requests", r, 10_000))
        self._bump()
        self.log(f"[request] {text}")
        return r

    def pending_requests(self) -> list[dict]:
        return [r for r in self.data["requests"] if r["status"] == "pending"]

    def complete_request(self, rid: str, result: str = "", status: str = "done") -> dict:
        r = next((x for x in self.data["requests"] if x["id"] == rid), None)
        if r is None:
            raise KeyError(f"request {rid} not found")
        self._apply(("update", "requests", rid, {"status": status, "result": result, "done_ts": _now()}))
        self._bump()
        self.log(f"[request {status}] {r['text']} -> {result}")
        return r

    def add_suggestion(self, text: str, patch: dict | None = None, kind: str = "info") -> dict:
        s = {"id": uuid.uuid4().hex[:8], "ts": _now(), "text": text, "patch": patch or {}, "kind": kind,
             "status": "open"}
        self._apply(("append", "suggestions", s, 10_000))
        self._bump()
        self.log(f"[suggest] {text}")
        return s

    def resolve_suggestion(self, sid: str, accept: bool) -> dict:
        s = next((x for x in self.data["suggestions"] if x["id"] == sid), None)
        if s is None or s["status"] != "open":
            raise KeyError(f"suggestion {sid} not found or already resolved")
        self._apply(("update", "suggestions", sid, {"status": "accepted" if accept else "rejected"}))
        if accept and s["patch"]:
            self.set_many(s["patch"], actor="human", summary=f"accepted suggestion: {s['text']}", force=True)
        else:
            self._bump()
        self.log(f"[suggestion {s['status']}] {s['text']}")
        return s


@contextlib.contextmanager
def _file_lock(path: Path):
    """Cross-process lock around read-check-write of one project file (a .lock file created exclusively)."""
    lock = path.with_suffix(path.suffix + ".lock")
    deadline = time.monotonic() + LOCK_WAIT_SECONDS
    while True:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            if _lock_age_seconds(lock) > STALE_LOCK_SECONDS:
                lock.unlink(missing_ok=True)
            elif time.monotonic() > deadline:
                raise TimeoutError(f"project file is busy: {lock}")
            else:
                time.sleep(0.02)
    try:
        yield
    finally:
        os.close(fd)
        lock.unlink(missing_ok=True)


def _retry_while_busy(action, attempts: int = 100, delay_seconds: float = 0.02):
    """Windows refuses to open or replace a file for the moment another process replaces it (sharing violation,
    PermissionError); retry for up to about 2 s. Elsewhere the first try succeeds."""
    for attempt in range(attempts):
        try:
            return action()
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(delay_seconds)


def _lock_age_seconds(lock: Path) -> float:
    """Age of a lock file; 0 when it vanished between the failed create and this check (just retry)."""
    try:
        return time.time() - lock.stat().st_mtime
    except FileNotFoundError:
        return 0.0


def _short(v) -> str:
    s = json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v
    return s if len(s) <= 40 else s[:37] + "..."


def _deep_update(base: dict, over: dict):
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _deep_update(base[k], v)
        else:
            base[k] = v
