"""A local log of which recipe was picked, to tell whether the hub is used.

One JSON line per pick: time, recipe id, shell. Never the command text.
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone

from .store import hub_home


def _path():
    return hub_home() / "usage.jsonl"


def record(recipe_id: str, shell: str) -> None:
    try:
        path = _path()
        path.parent.mkdir(parents=True, exist_ok=True)
        entry = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "id": recipe_id, "shell": shell}
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry) + "\n")
    except OSError:
        pass  # the log must never break a pick


def entries() -> list[dict]:
    path = _path()
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and "id" in entry and "at" in entry:
            out.append(entry)
    return out


def counts() -> dict[str, int]:
    return dict(Counter(e["id"] for e in entries()))
