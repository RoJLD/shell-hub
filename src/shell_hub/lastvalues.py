"""The last value given to each parameter of each recipe, offered again at the next pick.

Kept in `values.json` of the hub's home, beside the usage log, and never in the recipes. A value that looks
like a secret, or whose parameter is named like one, is not kept.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from .secrets import looks_secret
from .store import hub_home

_SECRET_NAME = re.compile(r"pass|secret|token|key|credential|pwd", re.IGNORECASE)
MAX_LENGTH = 400


def _path() -> Path:
    return hub_home() / "values.json"


def _read() -> dict[str, dict[str, str]]:
    try:
        data = json.loads(_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(r): {str(n): str(v) for n, v in vals.items()} for r, vals in data.items() if isinstance(vals, dict)}


def last(recipe_id: str) -> dict[str, str]:
    """The values last given to this recipe, by parameter name."""
    return _read().get(recipe_id, {})


def keepable(name: str, value: str) -> bool:
    return (bool(value) and len(value) <= MAX_LENGTH and "\n" not in value and not _SECRET_NAME.search(name)
            and not looks_secret(value) and not looks_secret(f"{name}={value}"))


def remember(recipe_id: str, values: dict[str, str]) -> None:
    """Keep the values that can be kept. A failure to write is not worth stopping a pick."""
    kept = {name: value for name, value in values.items() if keepable(name, value)}
    if not kept:
        return
    data = _read()
    data.setdefault(recipe_id, {}).update(kept)
    try:
        path = _path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    except OSError:
        pass
