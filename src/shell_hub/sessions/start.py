"""Start a session, new or left by a restart, and reach one that runs."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path

if sys.platform != "win32":
    raise ImportError("sessions are for Windows")

from ..errors import StoreError
from ..messages import t
from .channel import KILL, PipeConnection, connect
from .places import State, read_state, sessions_dir
from .system import private_folder, start_out_of_reach

# What Claude Code tells its own children: a `claude` typed in the session would take itself for one of them.
_OF_THE_AGENT = ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_SSE_PORT", "CLAUDE_PROJECT_DIR")


def reach(name: str) -> PipeConnection | None:
    """The session of this name if it runs."""
    state = read_state(name)
    return connect(state) if state else None


def end(name: str, state: State, connection: PipeConnection) -> None:
    """End a session that runs, with the programs that run in it."""
    with connection:
        connection.send_bytes(KILL)
        deadline = time.monotonic() + 20
        while (now := read_state(name)) and now.id == state.id:
            if time.monotonic() > deadline:
                raise StoreError(t("this session does not answer (process {pid})", pid=state.holder))
            time.sleep(0.05)


def _hub(module: str) -> tuple[list[str], dict[str, str]]:
    """The command that runs this module of the hub, and what it needs in its environment."""
    # Not the python.exe of a virtual environment: it only starts the real one, in a job of its own. The variable
    # tells the real one which environment it is in, as multiprocessing does.
    python = getattr(sys, "_base_executable", sys.executable)
    launcher = {} if python == sys.executable else {"__PYVENV_LAUNCHER__": sys.executable}
    return [python, "-m", module], launcher


def _holder() -> tuple[list[str], dict[str, str]]:
    """The command of the session process, and what it needs in its environment."""
    if getattr(sys, "frozen", False):
        return [sys.executable, "--hold-session"], {}
    return _hub("shell_hub.sessions.holder")


def _command(words: list[str]) -> tuple[list[str], dict[str, str]]:
    if getattr(sys, "frozen", False):
        return [sys.executable, *words], {}
    command, needed = _hub("shell_hub.cli")
    return [*command, *words], needed


def ask_for_window(words: list[str]) -> None:
    """Open a window that runs `hub sessions` with these words, and is nobody's child.

    Claude Code ends a server with all the processes it started, and those they started: the session would die with
    the agent. So a process in between opens the window, and is gone at once.
    """
    private_folder(sessions_dir())
    command, needed = _command(["mcp", "--window", *words])
    environment = {name: value for name, value in os.environ.items() if name not in _OF_THE_AGENT}
    # Not in the folder of the project: `python -m` would load the modules it finds there.
    start_out_of_reach(command, {**environment, **needed}, sessions_dir())


def open_window(words: list[str]) -> None:
    """The process in between."""
    command, needed = _command(["sessions", *words])
    subprocess.Popen(command, env={**os.environ, **needed}, creationflags=subprocess.CREATE_NEW_CONSOLE)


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

