"""What waits for the person in the Brain, as commands: a copy of `brain queue --all --json`, read by Ctrl+G.

The Brain needs some twenty seconds to build its queue, so the picker reads a copy in the hub's home and starts the
next reading behind itself when the copy is old, or once an entry was chosen. The Brain promises the keys `id`, `kind`,
`title`, `minutes`, `band`, `how` and `project` (its queue.schema.json, v 1); `detail`, `recommended` and `command` are
read when they are there.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from .brain import _clean as one_line
from .errors import StoreError
from .groups import Entry
from .home import hub_home
from .messages import t

V = 1
OLD = 10 * 60.0  # seconds before the queue is read again
LONGEST = 5 * 60.0  # seconds the Brain may take; a reading that started before that is dead
KEYS = ("id", "kind", "title", "minutes", "band", "how", "project", "detail", "recommended", "command")
OUTSIDE = "(other folders)"  # the Brain's name for what belongs to no project
TEXT = 600  # characters kept of each text

_REF = r"([\w][\w.:-]*)"  # nothing a shell reads as more than a word
_ANSWER = re.compile(rf"brain decision answer {_REF} <option>")
_APPLY = re.compile(rf"brain queue apply {_REF} ")
_MESSAGE = re.compile(rf"brain msg read {_REF}(?:,|$)")
_DONE = re.compile(rf"\bbrain queue done {_REF}$")
_PROJECT = re.compile(r"\w[\w.-]*")


# --- An entry as a command ---


def command_of(entry: dict[str, Any]) -> tuple[str, dict[str, dict]] | None:
    """The command an entry of the queue waits for and its parameters; None when only words say what to do."""
    how, project = one_line(entry.get("how")), str(entry.get("project") or "")
    brain = f"brain --project {project}" if _PROJECT.fullmatch(project) else "brain"
    if found := _ANSWER.match(how):
        option: dict[str, Any] = {"word": True, "help": t("the option, its number, or how its name starts")}
        if advised := one_line(entry.get("recommended")):
            option["default"] = advised
        return f"{brain} decision answer {found[1]} {{{{option}}}}", {"option": option}
    if found := _APPLY.match(how):
        return f"{brain} queue apply {found[1]}", {}
    if found := _MESSAGE.match(how):
        return f"{brain} msg read {found[1]}", {}
    if found := _DONE.search(how):
        return f"{brain} queue done {found[1]}", {}
    return None


def only_marks(command: str) -> bool:
    """True for a command that does nothing but say that the thing was done."""
    return " queue done " in command


def entry_of(raw: dict[str, Any]) -> Entry | None:
    """An entry of the queue for the picker, None when it holds no command."""
    made = command_of(raw)
    if made is None:
        return None
    command, params = made
    project, kind = one_line(raw.get("project")), str(raw.get("kind"))
    said = {"decision": t("a decision"), "action": t("an action"), "permission": t("a permission")}.get(kind, "")
    minutes = raw.get("minutes")
    reason = ", ".join(filter(None, (said, t("{count} min", count=minutes) if isinstance(minutes, int) else "")))
    note = one_line(raw.get("detail"))
    if raw.get("command") and " queue apply " in command:
        note = t("shows this command, then asks before running it: {command}", command=one_line(raw["command"]))
    elif only_marks(command):
        note = t("do it first; this only says that it is done. {what}", what=note).strip()
    return Entry(id=f"brain:{project}:{raw['id']}", intent=one_line(raw.get("title")) or str(raw["id"]),
                 variants={"any": command}, params=params, tags=["waits", "attend"],
                 who="" if project == OUTSIDE else project, reason=reason, note=note, on_pick=picked)


# --- The copy ---


def _off() -> bool:
    return os.environ.get("HUB_BRAIN", "").lower() in ("off", "0", "no")


def _file(name: str = "copy") -> Path:
    return hub_home() / f"brain-queue.{name}.json"


def _load(name: str) -> dict[str, Any]:
    try:
        held = json.loads(_file(name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return held if isinstance(held, dict) else {}


def _save(name: str, held: dict[str, Any]) -> None:
    path = _file(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    draft = path.with_suffix(f".{os.getpid()}.tmp")
    try:
        draft.write_text(json.dumps(held, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(draft, path)
    finally:
        draft.unlink(missing_ok=True)


def _time(held: dict[str, Any], name: str) -> float:
    value = held.get(name)
    return float(value) if isinstance(value, (int, float)) else 0.0


def read() -> tuple[list[dict[str, Any]], float]:
    """The entries of the copy in the Brain's order, and when it was read (0 when there is none)."""
    held = {} if _off() else _load("copy")
    entries = held.get("entries")
    if held.get("v") != V or not isinstance(entries, list):
        return [], 0.0
    return [e for e in entries if isinstance(e, dict) and e.get("id")], _time(held, "at")


def error() -> str:
    """Why the last reading failed, "" when it did not."""
    return one_line(_load("state").get("error"))


def picked() -> None:
    """An entry was put on the line: what the copy says of it is soon out of date."""
    _save("state", {**_load("state"), "picked": time.time()})


def _bands(documents: object) -> list[dict[str, Any]]:
    """The entries of every project, the most urgent band first; the Brain ranks them inside a project."""
    if not isinstance(documents, list):
        raise ValueError("not a list")
    if any(d.get("v") != V for d in documents):
        raise StoreError(t("this version of the Brain writes its queue in another way: hub update"))
    order = {"now": 0, "week": 1, "later": 2}
    found = [{"project": d["project"], **e} for d in documents for e in d["entries"]]
    found.sort(key=lambda e: (order.get(str(e.get("band")), 3), -float(e.get("score") or 0)))
    return [{k: v[:TEXT] if isinstance(v, str) else v for k in KEYS if (v := e.get(k)) not in (None, "")} for e in found]


def refresh() -> int:
    """Read the queue now, and keep it. The number of entries."""
    if _off():
        raise StoreError(t("the Brain is not read while HUB_BRAIN is off"))
    program = shutil.which("brain")
    if not program:
        raise StoreError(t("the brain command is not on the PATH"))
    started = time.time()
    _save("state", {"started": started})
    try:
        done = subprocess.run([program, "queue", "--all", "--json"], stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, encoding="utf-8", errors="replace", timeout=LONGEST, cwd=Path.home(),
                              env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        if done.returncode:
            raise StoreError(one_line((done.stderr.strip().splitlines() or [f"exit {done.returncode}"])[-1]))
        try:
            entries = _bands(json.loads(done.stdout))
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise StoreError(t("the queue of the Brain was not understood: {reason}", reason=repr(exc))) from exc
    except (StoreError, OSError, subprocess.TimeoutExpired) as exc:
        _save("state", {**_load("state"), "error": str(exc)})
        raise StoreError(str(exc)) from exc
    _save("copy", {"v": V, "at": started, "entries": entries})
    return len(entries)


def keep_fresh() -> None:
    """Start a reading behind the picker when the copy is old, unless one runs or was just tried."""
    if _off() or not shutil.which("brain"):
        return
    state, now = _load("state"), time.time()
    started, picked_at = _time(state, "started"), _time(state, "picked")
    copied = _time(_load("copy"), "at")
    running = started > copied and not state.get("error") and now - started < LONGEST
    if running or now - started < OLD and not picked_at > started:
        return
    hub = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, "-m", "shell_hub.cli"]
    flags: dict[str, Any] = {"start_new_session": True}
    if sys.platform == "win32":  # a console of its own, that nobody sees: closing the terminal does not end it
        flags = {"creationflags": subprocess.CREATE_NO_WINDOW}
    try:
        subprocess.Popen([*hub, "waiting", "refresh"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, cwd=Path.home(), **flags)
    except OSError:
        pass  # the copy stays as it is: the picker must open
