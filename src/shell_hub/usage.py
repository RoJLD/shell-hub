"""A local log of which recipe was picked, to tell whether the hub is used.

One JSON line per pick: time, recipe id, shell, and the name of the git repo it was made in. Never the command text.
Searches that found nothing go to a file of their own: time, words, shell. They tell which recipes are missing.

A log that grows past MAX_BYTES is set aside under a numbered name and a new one starts; only the newest
KEEP_FILES of these are kept.
"""

from __future__ import annotations

import json
import os
import time
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from . import project
from .secrets import looks_secret
from .store import Recipe, hub_home

PICKS, SEARCHES = "usage", "searches"
MAX_BYTES = 512 * 1024
KEEP_FILES = 3
MAX_WORDS = 80  # characters kept of a search


def _path(log: str = PICKS) -> Path:
    return hub_home() / f"{log}.jsonl"


def _aside(log: str) -> list[Path]:
    """The logs set aside, oldest first."""
    return sorted(hub_home().glob(f"{log}-*.jsonl"))


def _rotate(log: str) -> None:
    path = _path(log)
    if not path.is_file() or path.stat().st_size < MAX_BYTES:
        return
    # The Windows clock can give the same time twice in a row: the number always goes up, so no log is overwritten.
    last = max((int(n) for p in _aside(log) if (n := p.stem.removeprefix(f"{log}-")).isdecimal()), default=0)
    stamp = max(time.time_ns(), last + 1)
    os.replace(path, path.with_name(f"{log}-{stamp}.jsonl"))
    for old in _aside(log)[:-KEEP_FILES]:
        old.unlink()


def _write(log: str, entry: dict) -> None:
    try:
        path = _path(log)
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            _rotate(log)
        except OSError:
            pass  # another shell holds the file: next time
        entry = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), **entry}
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry) + "\n")
    except OSError:
        pass  # the log must never break a pick


def record(recipe_id: str, shell: str) -> None:
    here = project.name()
    _write(PICKS, {"id": recipe_id, "shell": shell, **({"project": here} if here else {})})


def record_empty(query: str, shell: str) -> None:
    """Remember a search that found nothing. A search that looks like it holds a secret is not kept."""
    words = " ".join(query.split())
    if words and not looks_secret(words):
        _write(SEARCHES, {"query": words[:MAX_WORDS], "shell": shell})


def _read(path: Path, key: str) -> list[dict]:
    out: list[dict] = []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return out
    for line in text.splitlines():
        try:
            entry = json.loads(line)
            if isinstance(entry, dict) and isinstance(entry.get(key), str):
                datetime.fromisoformat(entry["at"])
                out.append(entry)
        except (ValueError, KeyError, TypeError):
            continue
    return out


def _all(log: str, key: str) -> list[dict]:
    return [entry for path in [*_aside(log), _path(log)] for entry in _read(path, key)]


def entries() -> list[dict]:
    """Every pick, oldest first."""
    return _all(PICKS, "id")


def empty_searches() -> list[dict]:
    """Every search that found nothing, oldest first."""
    return _all(SEARCHES, "query")


def counts() -> dict[str, int]:
    return dict(Counter(e["id"] for e in entries()))


def picked_in(name: str | None) -> Counter[str]:
    """How often each recipe was picked in the project of this name."""
    return Counter(e["id"] for e in entries() if name and e.get("project") == name)


def order(recipes: list[Recipe]) -> dict[str, int]:
    """What settles a tie in a search, the highest first: picks in the current project, then picks anywhere.

    A recipe the project keeps counts as picked there once, so that it shows before anyone has used it.
    """
    everywhere = Counter(counts())
    here = picked_in(project.name())
    here.update(r.id for r in recipes if r.of_project)
    step = sum(everywhere.values()) + 1  # one pick here weighs more than all those made elsewhere
    return {recipe_id: here[recipe_id] * step + everywhere[recipe_id] for recipe_id in {*here, *everywhere}}


def day(entry: dict) -> date:
    """The day of an entry, in the time zone of this machine."""
    return datetime.fromisoformat(entry["at"]).astimezone().date()


def prune(days: int) -> int:
    """Forget what is older than this many days, in both logs; returns how many entries went."""
    start = datetime.now().astimezone().date() - timedelta(days=days)
    gone = 0
    for log, key in ((PICKS, "id"), (SEARCHES, "query")):
        for path in [*_aside(log), _path(log)]:
            found = _read(path, key)
            kept = [e for e in found if day(e) > start]
            if len(kept) == len(found):
                continue
            gone += len(found) - len(kept)
            if not kept:
                path.unlink()
                continue
            fresh = path.with_suffix(".tmp")
            fresh.write_text("".join(json.dumps(e) + "\n" for e in kept), encoding="utf-8", newline="\n")
            os.replace(fresh, path)
    return gone
