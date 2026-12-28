"""Start a session, new or left by a restart, and reach one that runs."""

from __future__ import annotations

import json
import os
import sys
import time
from dataclasses import asdict
from pathlib import Path

if sys.platform != "win32":
    raise ImportError("sessions are for Windows")

from ..errors import StoreError
from ..messages import t
from .channel import PipeConnection, connect
from .places import State, read_state, sessions_dir
from .system import private_folder, start_out_of_reach


def reach(name: str) -> PipeConnection | None:
    """The session of this name if it runs."""
    state = read_state(name)
    return connect(state) if state else None


def _holder() -> tuple[list[str], dict[str, str]]:
    """The command of the session process, and what it needs in its environment."""
    if getattr(sys, "frozen", False):
        return [sys.executable, "--hold-session"], {}
    # Not the python.exe of a virtual environment: it only starts the real one, in a job of its own. The variable
    # tells the real one which environment it is in, as multiprocessing does.
    python = getattr(sys, "_base_executable", sys.executable)
    launcher = {} if python == sys.executable else {"__PYVENV_LAUNCHER__": sys.executable}
    return [python, "-m", "shell_hub.sessions.holder"], launcher


def start(name: str, state: State, size: os.terminal_size) -> PipeConnection:
    private_folder(sessions_dir())
    log = sessions_dir() / f"{name}.log"
    given = {"name": name, "state": asdict(state), "cols": size.columns, "rows": size.lines, "log": str(log)}
    command, needed = _holder()
    # Its folder is not that of the user, which could then be neither moved nor deleted.
    process = start_out_of_reach(
        command, {**os.environ, **needed, "HUB_SESSION_START": json.dumps(given)}, sessions_dir())
    deadline = time.monotonic() + 120  # a busy computer takes its time, and giving up would leave it running
    while True:
        # Look at the process first: what it wrote before it ended is then there to read.
        ended = process is not None and process.poll() is not None
        if connection := reach(name):
            return connection
        if ended or time.monotonic() > deadline:
            raise StoreError(t("the session did not start: {reason}", reason=_last_line(log)))
        time.sleep(0.05)


def _last_line(log: Path) -> str:
    try:
        lines = log.read_text(encoding="utf-8", errors="replace").split("\n")
    except OSError:
        lines = []
    return next((line.strip() for line in reversed(lines) if line.strip()), t("see {file}", file=log))

