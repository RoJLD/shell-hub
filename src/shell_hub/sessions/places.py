"""Where sessions are written down: one file per session, that says how to reach it and how to start it again."""

from __future__ import annotations

import json
import os
import re
import time
from collections.abc import Callable
from dataclasses import MISSING, asdict, dataclass, fields
from pathlib import Path
from typing import TypeVar

from ..errors import StoreError
from ..messages import t

T = TypeVar("T")

_DEVICES = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)", re.IGNORECASE)  # Windows takes nul.json for the device


@dataclass
class State:
    """One session. With `folder` and `venv`, it is also what a restart of Windows leaves of it."""

    id: str  # a name can serve again, this cannot
    shell: str  # one of shells.SHELLS, or "" for another program
    command: list[str]
    folder: str
    venv: str  # the Python virtual environment in use, "" without one
    started: float
    address: str
    key: str
    holder: int
    agent: str = ""  # the program that opened it through `hub mcp`: it may type there, and in no other
    lot: str = ""  # the item of the Brain it is for, `brain:<project>:<item>`, when the person chose one


def sessions_dir() -> Path:
    """Not in ~/.hub, which `hub sync` can publish: these files hold the key of each session."""
    return Path(os.environ.get("HUB_SESSIONS") or Path(os.environ["LOCALAPPDATA"], "shell-hub", "sessions"))


def checked(name: str) -> str:
    if not re.fullmatch(r"[\w-]{1,64}", name) or _DEVICES.fullmatch(name):
        raise StoreError(t("{name!r} cannot name a session: use letters, digits, - and _", name=name))
    return name


def name_for(folder: str) -> str:
    """The name of a session opened in this folder without a name."""
    name = re.sub(r"[^\w-]+", "-", Path(folder).name).strip("-")[:64]
    return name if name and not _DEVICES.fullmatch(name) else "main"


def state_file(name: str) -> Path:
    return sessions_dir() / f"{checked(name)}.json"


def patiently(action: Callable[[], T]) -> T:
    """Do it, again for a while if refused: another program, an antivirus say, may be reading a file just written."""
    deadline = time.monotonic() + 10
    while True:
        try:
            return action()
        except PermissionError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.05)


def write_state(name: str, state: State) -> None:
    """All of it or nothing, on the disk itself: it must survive a power cut."""
    path = state_file(name)
    draft = path.with_suffix(f".{os.getpid()}.tmp")
    try:
        with open(draft, "w", encoding="utf-8") as file:
            json.dump(asdict(state), file)
            file.flush()
            os.fsync(file.fileno())
        patiently(lambda: draft.replace(path))
    finally:
        draft.unlink(missing_ok=True)


def read_state(name: str) -> State | None:
    try:
        held = json.loads(patiently(lambda: state_file(name).read_text(encoding="utf-8")))
        # A field with a default came later: a session opened by an older hub does not have it.
        return State(**{field.name: held[field.name] for field in fields(State)
                        if field.name in held or field.default is MISSING})
    except FileNotFoundError:
        return None
    except (ValueError, KeyError, TypeError) as exc:
        raise StoreError(t("{file} is damaged: delete it to forget this session", file=state_file(name))) from exc


def forget(name: str) -> None:
    patiently(lambda: state_file(name).unlink(missing_ok=True))


def names() -> list[str]:
    return sorted((path.stem for path in sessions_dir().glob("*.json")), key=str.lower)
