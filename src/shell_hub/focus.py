"""The task of the focus session in progress, read from the files of App Focus and never written.

App Focus's connector keeps two files in `~/.focus-connector` (`$FOCUS_CONNECTOR_HOME`): `lease.json`, the session and
the device that holds it, and `snapshot.json`, the tasks it took from the Brain's queue, each with what the owner does
to clear it. A session on the phone is seen here too, once the connector of this computer knows it.

The connector does not write its heartbeats, so a session whose app was closed looks open: one that runs counts until
some minutes past its end, a paused one for half a day.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

from .brain import _clean

V = 1
LATE = 15 * 60  # seconds a session may run over
PAUSED = 12 * 3600  # seconds a pause counts as one
LARGEST = 20_000_000


@dataclass
class Task:
    title: str
    ref: str  # brain:<project>:<item>, "" for a task that is not the Brain's
    minutes_left: int
    paused: bool = False
    entries: list[dict] = field(default_factory=list)  # of the Brain's queue: id, kind, title, minutes, how

    @property
    def project(self) -> str:
        return self.ref.split(":", 2)[1] if self.ref.startswith("brain:") and self.ref.count(":") >= 2 else ""

    @property
    def item(self) -> str:
        return self.ref.split(":", 2)[2] if self.project else ""


def folder() -> Path:
    return Path(os.environ.get("FOCUS_CONNECTOR_HOME") or Path.home() / ".focus-connector")


def _read(name: str) -> tuple[dict, float]:
    """(the file's object, when it was written); an empty one when it is missing, unreadable or of another version."""
    path = folder() / name
    try:
        stat = path.stat()
        data = json.loads(path.read_text(encoding="utf-8")) if stat.st_size <= LARGEST else {}
    except (OSError, ValueError, RecursionError):
        return {}, 0
    return (data, stat.st_mtime) if isinstance(data, dict) and data.get("v") == V else ({}, 0)


def _number(value: object) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def current(now: float | None = None) -> Task | None:
    """The task in progress in App Focus, or None: no app here, no session, or HUB_FOCUS=off."""
    if os.environ.get("HUB_FOCUS", "").lower() in ("off", "0", "no"):
        return None
    now = time.time() if now is None else now
    kept, written = _read("lease.json")
    lease = kept.get("lease")
    if not isinstance(lease, dict):
        return None
    ends, left = _number(lease.get("ends_at_ms")), _number(lease.get("remaining_sec_when_paused"))
    if lease.get("state") == "running" and ends is not None and now < ends / 1000 + LATE:
        seconds, paused = ends / 1000 - now, False
    elif lease.get("state") == "paused" and left is not None and now < written + PAUSED:
        seconds, paused = left, True
    else:
        return None
    snapshot, _ = _read("snapshot.json")
    wanted, refs = lease.get("task_id"), snapshot.get("refs")
    tasks = snapshot.get("tasks") if isinstance(snapshot.get("tasks"), list) else []
    task = next((x for x in tasks if isinstance(x, dict) and x.get("task_id") == wanted), {})
    ref = _clean(task.get("external_ref") or (refs.get(wanted) if isinstance(refs, dict) else ""))
    title = _clean(task.get("title")) or ref.rpartition(":")[2]
    if not title:  # a deck of cards, a show: the connector keeps no name for it in these files
        return None
    known = task.get("brain_entry")
    entries = known.get("entries") if isinstance(known, dict) else None
    return Task(title, ref, max(0, round(seconds / 60)), paused,
                [e for e in entries if isinstance(e, dict)] if isinstance(entries, list) else [])
