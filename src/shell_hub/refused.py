"""What a person refused, so that a model does not propose it again.

One JSON line per refusal in `refused.jsonl`: time, what was asked for (a recipe id, or the words given to
`hub ask`), the shell, the command. A null command means that a model itself found no equivalent; `by` says which,
for another one may find it. The file stays on this machine; the refused commands go back to the model with the next question about the same thing.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from .store import hub_home


def _path():
    return hub_home() / "refused.jsonl"


def same(command: str) -> str:
    """Two commands that differ only by their blank space are the same."""
    return " ".join(command.split())


def _entries() -> list[dict]:
    path = _path()
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and "about" in entry and "shell" in entry:
            out.append(entry)
    return out


def _write(entries: list[dict], mode: str) -> None:
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open(mode, encoding="utf-8", newline="\n") as handle:
        for entry in entries:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _add(entry: dict) -> None:
    _write([{"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), **entry}], "a")


def remember(about: str, shell: str, command: str) -> None:
    _add({"about": about, "shell": shell, "command": command})


def remember_no_equivalent(about: str, shell: str, translator: str) -> None:
    if not no_equivalent(about, shell, translator):
        _add({"about": about, "shell": shell, "command": None, "by": translator})


def commands(about: str, shell: str) -> list[str]:
    """The refused commands, oldest first, once each."""
    found = [e["command"] for e in _entries()
             if e["about"] == about and e["shell"] == shell and isinstance(e.get("command"), str)]
    return list(dict.fromkeys(found))


def no_equivalent(about: str, shell: str, translator: str) -> bool:
    return any(e["about"] == about and e["shell"] == shell and e.get("command") is None
               and e.get("by") == translator for e in _entries())


def forget(about: str, shell: str) -> None:
    entries = _entries()
    kept = [e for e in entries if (e["about"], e["shell"]) != (about, shell)]
    if len(kept) != len(entries):
        _write(kept, "w")
