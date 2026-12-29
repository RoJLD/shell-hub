"""The coding agents of this computer and what each is doing.

Claude Code says it itself, through `claude agents --json`, its interface for other programs. Nothing is added to its
settings, and nothing is read in its files.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from . import project
from .errors import StoreError
from .messages import t

WAITING, FAILED, WORKING, DONE, IDLE, STOPPED = "waiting", "failed", "working", "done", "idle", "stopped"
ORDER = (WAITING, FAILED, WORKING, DONE, IDLE, STOPPED)  # who needs the person comes first
# The words of Claude Code. `state` is that of the work of a background agent, `status` that of a live process.
_STATES = {"blocked": WAITING, "working": WORKING, "done": DONE, "failed": FAILED, "stopped": STOPPED}
_STATUSES = {"waiting": WAITING, "busy": WORKING, "idle": IDLE}


@dataclass
class Agent:
    agent: str  # which program: "claude"
    key: str  # the same from one look to the next
    name: str
    state: str  # one of ORDER, or a word of the program that the hub does not know
    waiting_for: str
    folder: str
    project: str  # the git repo of the folder, "" outside one
    background: bool
    started: float
    pid: int | None  # None when its process has ended
    id: str  # what `claude attach` takes, "" for an agent that lives in a terminal
    session: str = ""  # the session of `hub sessions` it runs in

    @property
    def old(self) -> bool:
        """Its process has ended, it asks for nothing, and it dates from before yesterday."""
        return self.pid is None and self.state in (DONE, FAILED, STOPPED) and time.time() - self.started > 24 * 3600

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


def _clean(value: object) -> str:
    """A name comes from what was typed or read: a control character in it would act on the terminal."""
    text = value if isinstance(value, str) else ""
    return " ".join("".join(c if c.isprintable() else " " for c in text).split())


def _project(folder: str) -> str:
    here = Path(folder)
    try:
        top = next((f for f in (here, *here.parents) if (f / ".git").exists()), None)
    except OSError:
        return ""
    return _clean(project.name(top)) if top else ""


def _agent(entry: dict) -> Agent:
    state, status = _clean(entry.get("state")), _clean(entry.get("status"))
    # An open question counts whatever the work is said to be.
    said = WAITING if status == "waiting" else _STATES.get(state, state) or _STATUSES.get(status, status)
    folder, pid, short = _clean(entry.get("cwd")), entry.get("pid"), _clean(entry.get("id"))
    started = float(entry.get("startedAt") or 0) / 1000
    return Agent(
        agent="claude", key=_clean(entry.get("sessionId")) or short or f"{pid}-{started}",
        name=_clean(entry.get("name")), state=said, waiting_for=_clean(entry.get("waitingFor")), folder=folder,
        project=_project(folder) if folder else "", background=entry.get("kind") == "background", started=started,
        pid=pid if isinstance(pid, int) else None, id=short)


def parse(text: str) -> list[Agent]:
    """What `claude agents --json` printed, those who need the person first, then the latest."""
    try:
        found = [_agent(entry) for entry in json.loads(text)]
    except (ValueError, TypeError, AttributeError) as exc:
        raise StoreError(t("the answer of claude agents --json was not understood: {reason}", reason=exc)) from exc
    return sorted(found, key=lambda a: (ORDER.index(a.state) if a.state in ORDER else len(ORDER), -a.started))


def read() -> list[Agent]:
    """Every agent of Claude Code on this computer, those that ended too."""
    claude = shutil.which("claude")
    if not claude:
        raise StoreError(t("Claude Code was not found: its claude command must be on the PATH"))
    try:
        # From the home folder: the list is the same everywhere, and no project has a say in it.
        done = subprocess.run([claude, "agents", "--json", "--all"], stdin=subprocess.DEVNULL, capture_output=True,
                              encoding="utf-8", errors="replace", timeout=60, cwd=Path.home())
    except subprocess.TimeoutExpired as exc:
        raise StoreError(t("claude agents --json does not answer")) from exc
    if done.returncode:
        lines = [line for line in map(_clean, done.stderr.splitlines()) if line]
        raise StoreError(t("claude agents --json failed; an old Claude Code does not have it (claude update): {reason}",
                           reason=lines[0] if lines else done.returncode))
    return parse(done.stdout)


def now_waiting(before: list[Agent], after: list[Agent]) -> list[Agent]:
    """Those that wait for the person and did not at the look before."""
    waited = {agent.key for agent in before if agent.state == WAITING}
    return [agent for agent in after if agent.state == WAITING and agent.key not in waited]
