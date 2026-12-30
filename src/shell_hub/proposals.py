"""The commands an agent proposes to the person, with their reason, until the person takes them in Ctrl+G or refuses them.

An agent proposes with `hub propose` or the tool `propose_command` of `hub mcp`. Nothing is run here. One JSON file per
proposal in the hub's home, which `hub sync` leaves out: two agents may propose at the same time.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import time
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from .brain import _clean as one_line
from .errors import StoreError
from .home import hub_home
from .messages import t

WAITING, PLACED, REFUSED = "waiting", "placed", "refused"
KEPT = 7 * 24 * 3600.0  # seconds: an older one says nothing of today
MOST = 20  # waiting at the same time: more would hide what matters
LONGEST, LONGEST_WHY = 2000, 200  # characters
_ID = re.compile(r"[0-9a-f]{6}")


@dataclass
class Proposal:
    id: str
    command: str
    why: str
    by: str
    shell: str  # the one it is written for
    folder: str  # where it is meant to run
    at: float
    state: str = WAITING


def _folder() -> Path:
    return hub_home() / "proposals"


def _write(proposal: Proposal) -> None:
    path = _folder() / f"{proposal.id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    draft = path.with_suffix(f".{os.getpid()}.tmp")
    try:
        draft.write_text(json.dumps(asdict(proposal), ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(draft, path)
    finally:
        draft.unlink(missing_ok=True)


def _read(path: Path) -> Proposal | None:
    """None for a file that is not whole, or not ours: what it holds would go on the person's line."""
    try:
        found = Proposal(**json.loads(path.read_text(encoding="utf-8")))
        texts = (found.command, found.why, found.by, found.shell, found.folder, found.state)
        if found.id != path.stem or not all(isinstance(x, str) for x in texts) or _problem(found.command):
            return None
        found.at = float(found.at)
    except (OSError, ValueError, TypeError):
        return None
    return replace(found, why=one_line(found.why), by=one_line(found.by))


def everything() -> list[Proposal]:
    """Those of the last days, whatever became of them, the newest first."""
    found = [p for path in _folder().glob("*.json") if (p := _read(path))]
    return sorted((p for p in found if time.time() - p.at < KEPT), key=lambda p: -p.at)


def waiting() -> list[Proposal]:
    return [p for p in everything() if p.state == WAITING]


def _problem(command: str) -> str:
    """Why this command cannot be proposed, "" when it can."""
    from .proposal import hidden
    from .secrets import looks_secret

    if not command.strip():
        return t("there is no command")
    if len(command) > LONGEST:
        return t("the command is longer than {most} characters: put it in a script", most=LONGEST)
    if "\n" in command or "\t" in command:
        return t("one line only: put several in a script, or propose them one by one")
    if hidden(command):
        return t("the proposal holds characters a terminal does not show")
    if looks_secret(command):
        return t("the proposal looks like it holds a secret")
    return ""


def add(command: str, why: str, by: str, shell: str, folder: str) -> Proposal:
    """Propose a command. The same one, still waiting, is not added twice."""
    from .secrets import looks_secret

    command, why = command.strip(), one_line(why)[:LONGEST_WHY]
    problem = _problem(command)
    if not problem and not why:
        problem = t("say why: the person decides from it")
    if not problem and looks_secret(why):
        problem = t("the reason looks like it holds a secret")
    if not problem and not os.path.isdir(folder):
        problem = t("no folder {folder}", folder=folder)
    if problem:
        raise StoreError(problem)
    folder = os.path.abspath(folder)
    held = waiting()
    for one in held:
        if (one.command, one.shell, one.folder) == (command, shell, folder):
            return one
    if len(held) >= MOST:
        raise StoreError(t("{count} commands wait already: the person has to look at them first", count=len(held)))
    _purge()
    made = Proposal(secrets.token_hex(3), command, why, one_line(by)[:40] or "agent", shell, folder, time.time())
    _write(made)
    return made


def _purge() -> None:
    for path in _folder().glob("*.json"):
        try:
            if time.time() - path.stat().st_mtime > KEPT:
                path.unlink()
        except OSError:
            continue  # another hub did it


def settle(number: str, state: str) -> Proposal:
    """The person took it, refused it, or wants it back in the list."""
    found = _read(_folder() / f"{number}.json") if _ID.fullmatch(number) else None
    if not found:
        raise StoreError(t("no proposed command {id}", id=number))
    found.state = state
    _write(found)
    return found
