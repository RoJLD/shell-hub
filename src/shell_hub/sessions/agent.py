"""What `hub mcp` does with a session: open it in a window, type in it, read it.

An agent types only in the sessions it opened, and only while a window shows them: nothing it runs is out of sight.
What it is told is in English, like the names of its tools; only what a person reads is translated.
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from dataclasses import dataclass

if sys.platform != "win32":
    raise ImportError("sessions are for Windows")

from ..errors import StoreError
from . import shells
from .channel import READ, TYPE, PipeConnection, connect
from .places import State, checked, forget, name_for, read_state
from .start import ask_for_window, end
from .view import Command, View

STARTING = 120.0  # seconds for a window to come and a shell to load its profile
NOT_STARTED = 20.0  # after which a typed line that did not start is said to be incomplete
ANSWER = 10.0
# Empty the line being typed: both halves, from the cursor.
_EMPTY_LINE = {"pwsh": "\x1b[1;5F\x1b[1;5H", "powershell": "\x1b[1;5F\x1b[1;5H", "bash": "\x05\x15", "wsl": "\x05\x15"}


@dataclass
class Look:
    """A session at one moment."""

    text: list[str]
    running: Command | None
    ready: bool
    attached: bool


class Watched:
    """One session, followed through a connection that takes nothing from its window."""

    def __init__(self, name: str, connection: PipeConnection):
        self.name = name
        self.attached = False
        self.view: View | None = None
        self._connection = connection
        self._at = 0

    def __enter__(self) -> Watched:
        return self

    def __exit__(self, *_: object) -> None:
        self._connection.close()

    def _ask(self, message: bytes) -> bytes:
        try:
            self._connection.send_bytes(message)
            if not self._connection.poll(ANSWER):
                raise StoreError(f"the session {self.name} does not answer: it was opened by an older hub, or it is stuck")
            return self._connection.recv_bytes()
        except (EOFError, OSError) as exc:
            raise StoreError(f"the session {self.name} has ended") from exc

    def look(self) -> View:
        """Read what was drawn since the last look."""
        head, _, data = self._ask(READ + str(self._at).encode()).partition(b"\n")
        said = json.loads(head)
        if not self.view:
            self.view = View(said["cols"], said["rows"], said["mark"])
        self.view.resize(said["cols"], said["rows"])
        self.view.feed(data, gap=said["start"] > self._at)
        self._at, self.attached = said["end"], said["attached"]
        return self.view

    def type(self, text: str, by: str) -> None:
        self._ask(TYPE + json.dumps({"by": by, "text": text}).encode())


def _state(name: str) -> State:
    state = read_state(name)
    if not state:
        raise StoreError(f"no session is called {name}: list_sessions gives their names")
    return state


def watch(name: str) -> Watched:
    connection = connect(_state(name))
    if not connection:
        raise StoreError(f"the session {name} is stopped: open_session starts it again if an agent opened it")
    return Watched(name, connection)


def _mine(name: str) -> State:
    state = _state(name)
    if not state.agent:
        raise StoreError(f"{name} is a session of the user: you can read it, not type in it or close it. "
                         "Open one of your own with open_session.")
    return state


def _in_sight(session: Watched) -> None:
    if not session.attached:
        raise StoreError(f"no window shows {session.name}, and the user must see what you type: "
                         "open_session shows it again")


def _pause(cancelled: threading.Event, seconds: float) -> None:
    if cancelled.wait(seconds):
        raise StoreError("cancelled")


# --- The tools ---


def open_session(name: str | None, shell: str | None, folder: str | None, by: str, default_shell: str,
                 cancelled: threading.Event) -> tuple[str, Look]:
    """Open a session, or show again one that an agent opened. Its name, and what it shows once its shell is ready."""
    folder = os.path.abspath(folder or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    if not os.path.isdir(folder):
        raise StoreError(f"there is no folder {folder}")
    # Not the name that the user's own `hub sessions open` would take in this folder.
    name = checked(name or f"{name_for(folder)[:58]}-agent")
    state = read_state(name)
    if state:
        _mine(name)
        connection = connect(state)
        if connection:
            with Watched(name, connection) as session:
                if shell and shell != state.shell:
                    raise StoreError(f"{name} already runs {state.shell}: choose another name")
                view = session.look()
                if session.attached:
                    return name, Look(view.text(), view.running, view.ready, True)
            shell = None  # it runs: only its window is missing
    else:
        shell = shell or default_shell
    if shell:
        shells.program(shell)  # says so when it is not installed
    ask_for_window(["open", name, "--agent", by, "--folder", folder, *(["--shell", shell] if shell else [])])
    deadline = time.monotonic() + STARTING
    while True:
        _pause(cancelled, 0.2)
        state = read_state(name)
        connection = connect(state) if state else None
        if connection:
            break
        if time.monotonic() > deadline:
            raise StoreError(f"the window of {name} did not open. The user can try: hub sessions open {name}")
    with Watched(name, connection) as session:
        while True:
            view = session.look()
            if session.attached and (view.ready or view.running) or time.monotonic() > deadline:
                _pause(cancelled, 0.3)  # the shell says that it is ready just before it draws its prompt
                view = session.look()
                return name, Look(view.text(), view.running, view.ready, session.attached)
            _pause(cancelled, 0.1)


def run(name: str, command: str, wait: float, by: str, cancelled: threading.Event) -> tuple[Command | None, list[str]]:
    """Type a command at the prompt and wait for its end. The command as the shell took it, None if it did not start,
    and what it wrote."""
    if not command.strip() or any(ord(c) < 32 or ord(c) == 127 for c in command):
        raise StoreError("give one line, without tab or line break: join commands with ; or put them in a script file")
    state = _mine(name)
    if state.shell not in shells.SHELLS:
        raise StoreError(f"{name} runs no shell the hub can follow: use send_keys and read_session")
    with watch(name) as session:
        view = session.look()
        _in_sight(session)
        deadline = time.monotonic() + ANSWER
        while not view.ready:
            if view.running:
                what = "a command" if view.running.secret else view.running.typed or "a command"
                raise StoreError(f"{name} is busy with: {what}. Wait with read_session, "
                                 "or stop it with send_keys and the key ctrl-c")
            if time.monotonic() > deadline:
                raise StoreError(f"{name} shows no prompt the hub knows: look at it with read_session")
            _pause(cancelled, 0.1)
            view = session.look()
        before = len(view.commands)
        session.type(_EMPTY_LINE[state.shell], by)  # the user may have begun a line, and yours would end it
        session.type(command + "\r", by)
        begun = time.monotonic()
        pause = 0.05
        while True:
            _pause(cancelled, pause)
            pause = min(0.5, pause * 1.2)
            view = session.look()
            passed = time.monotonic() - begun
            done = view.commands[before] if len(view.commands) > before else None
            if done and (done.ended or passed > wait) or not done and passed > min(wait, NOT_STARTED):
                return done, view.output(done) if done else view.text()


def read(name: str, wait: float, cancelled: threading.Event) -> Look:
    """What a session shows, once its running command has ended or `wait` seconds have passed."""
    with watch(name) as session:
        deadline = time.monotonic() + wait
        while True:
            view = session.look()
            if not view.running or time.monotonic() >= deadline:
                return Look(view.text(), view.running, view.ready, session.attached)
            _pause(cancelled, 0.3)


def keys(name: str, typed: str, by: str, cancelled: threading.Event) -> Look:
    _mine(name)
    with watch(name) as session:
        session.look()
        _in_sight(session)
        session.type(typed, by)
        _pause(cancelled, 0.7)  # let it answer
        view = session.look()
        return Look(view.text(), view.running, view.ready, session.attached)


def close(name: str) -> None:
    """End a session that an agent opened, with the programs that run in it."""
    state = _mine(name)
    connection = connect(state)
    if connection:
        end(name, state, connection)
    else:
        forget(name)
