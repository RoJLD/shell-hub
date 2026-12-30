"""The session itself: one process without a window, which holds the console of one shell.

Started by start.py. It imports nothing outside the standard library, so that it keeps no file of an installed hub
open, which would stand in the way of an update.
"""

from __future__ import annotations

import hashlib
import json
import os
import queue
import secrets
import sys
import threading
import time
import traceback
from multiprocessing import AuthenticationError

if sys.platform != "win32":
    raise ImportError("sessions are for Windows")

from . import shells, ssh
from .channel import (
    ATTACH,
    DETACH,
    ENDED,
    INFO,
    INPUT,
    KILL,
    LEFT,
    LOT,
    NAMED,
    OUTPUT,
    READ,
    RENAME,
    SIZE,
    TAKEN,
    TYPE,
    Door,
    PipeConnection,
    welcome,
)
from .conpty import CHUNK, PseudoConsole, kernel32
from .places import State, forget, sessions_dir, state_file, write_state
from .record import Recorder
from .replay import Answering, Replay
from .system import take_name, windows_is_stopping

# At a new size the console draws all its lines again, but not the empty ones below: what the window showed there
# would stay. Colours and cursor are put back as they were.
CLEAR = b"\x1b7\x1b[m\x1b[H\x1b[J\x1b8"
NAME_TAKEN = 3  # exit code: another process holds a session of this name
# How a console program ends when its console is closed under it, or when the system stops it.
STOPPED = (0xC000013A, 0x40010004)


def lost_not_ended(shell: str, code: int, asked: bool, stopping: bool) -> bool:
    """Did it end because Windows stops, rather than by `exit` or `hub sessions close`? Such a session stays written
    down, to be opened again, and so does one whose ssh lost its server. Another program than a shell can also end this way on a mere Ctrl+C."""
    return not asked and (stopping or bool(shell) and code in STOPPED or shell == ssh.SHELL and code in ssh.LOST)


class Window:
    """One attached window, seen from the session."""

    def __init__(self, connection: PipeConnection):
        self.connection = connection
        self.gone = False
        self._queue: queue.Queue[bytes] = queue.Queue(maxsize=64)
        self._sender = threading.Thread(target=self._send, daemon=True)
        self._sender.start()

    def put(self, message: bytes) -> None:
        """Wait for a slow window, as any terminal does, but never for one that is gone."""
        while not self.gone:
            try:
                return self._queue.put(message, timeout=0.2)
            except queue.Full:
                continue

    def dismiss(self, word: bytes) -> None:
        """Say a last word, without waiting for a window that listens no more."""
        self.gone = True  # frees the reader of the console, if it was waiting for that window
        try:
            self._queue.put_nowait(word)
        except queue.Full:
            self.connection.close()

    def end(self, word: bytes) -> None:
        """Say a last word after all the rest, and see it leave."""
        self.put(word)
        self._sender.join(5)

    def _send(self) -> None:
        try:
            while True:
                message = self._queue.get()
                self.connection.send_bytes(message)
                if message[:1] in (ENDED, TAKEN, LEFT):
                    return
        except OSError:
            self.gone = True


class Session:
    def __init__(self, name: str, state: State, cols: int, rows: int):
        self.name = name
        self.state = state
        self.size = cols, rows
        self.reserved = _reserve(name)
        self.door = Door()
        state.address, state.holder = self.door.address, os.getpid()
        self.key = secrets.token_bytes(32)
        state.key = self.key.hex()

        mark = secrets.token_hex(16)
        self.mark = mark
        self.reports = shells.Reports(mark)
        given = shells.environment(state.shell, mark, state.folder, state.venv)
        os.environ.update(given)
        if state.shell == "powershell":
            # From PowerShell 7 it would inherit a list of modules it cannot load. Without one, it makes its own.
            os.environ.pop("PSModulePath", None)
        self.replay = Replay()
        self.answering = Answering()
        self.window: Window | None = None
        self.seen = threading.Event()  # a window came
        self.closing = False
        self.lock = threading.Lock()  # the window and what it was sent
        self.writing = threading.Lock()  # the name and the file
        self.changed = threading.Event()
        self.drained = threading.Event()
        self.recorder: Recorder | None = None
        try:
            self.recorder = Recorder(name, state.id, state.command, cols, rows, mark)
        except Exception:
            traceback.print_exc()
        folder = state.folder if os.path.isdir(state.folder) else os.path.expanduser("~")
        self.console = PseudoConsole(shells.dressed(state.shell, state.command), cols, rows, folder)
        for each in given:
            os.environ.pop(each)
        threading.Thread(target=self._pump, daemon=True).start()

    def _record(self, what: str, *given: object) -> None:
        """Tell the recorder. What is kept of the session must never stop it."""
        if self.recorder:
            try:
                getattr(self.recorder, what)(*given)
            except Exception:
                traceback.print_exc()
                self.recorder = None

    def _pump(self) -> None:
        while data := self.console.read():
            with self.lock:
                self.replay.add(data)
                window = self.window
            if window:
                window.put(OUTPUT + data)
            elif answers := self.answering.answers(data):
                self.console.write(answers)
            self._record("feed", data)
            said = self.reports.feed(data)
            if said and said != (self.state.folder, self.state.venv):
                self.state.folder, self.state.venv = said
                self.changed.set()
        self.drained.set()

    def keep_written(self) -> None:
        """Write where the shell is, away from the thread that reads the console: a disk can be slow."""
        while True:
            self.changed.wait()
            self.changed.clear()
            with self.writing:
                if self.closing:
                    return
                try:
                    write_state(self.name, self.state)
                except OSError:
                    traceback.print_exc()

    def attach(self, connection: PipeConnection) -> Window:
        """Give the session to this window; the one that had it is told so."""
        window = Window(connection)
        with self.lock:
            before, self.window = self.window, window
            window.put(NAMED + self.name.encode())
            replay = self.replay.bytes()
            for start in range(0, len(replay), CHUNK):
                window.put(OUTPUT + replay[start:start + CHUNK])
        self.seen.set()
        if before:
            before.dismiss(TAKEN)
        return window

    def drawn(self, since: int) -> bytes:
        """What the console drew since this point: a line of JSON that says how to read it, then the bytes."""
        with self.lock:
            start, data = self.replay.since(since)
            said = {"start": start, "end": self.replay.total, "cols": self.size[0], "rows": self.size[1],
                    "mark": self.mark, "attached": self.window is not None}
        return json.dumps(said).encode() + b"\n" + data

    def leave(self, window: Window) -> None:
        window.gone = True
        with self.lock:
            if self.window is window:
                self.window = None

    def detach(self) -> None:
        with self.lock:
            window, self.window = self.window, None
        if window:
            window.dismiss(LEFT)

    def resize(self, cols: int, rows: int) -> None:
        with self.lock:
            if (cols, rows) == self.size:
                return
            self.size = cols, rows
            window = self.window
        if window:
            window.put(OUTPUT + CLEAR)
        self.console.resize(cols, rows)
        self._record("resize", cols, rows)

    def rename(self, name: str) -> bool:
        with self.writing:
            same = name.lower() == self.name.lower()  # only its capitals change
            reserved = self.reserved if same else take_name(_reservation(name))
            if not reserved:
                return False
            if not same and state_file(name).exists():
                kernel32.CloseHandle(reserved)
                return False
            before, self.name = self.name, name
            if same:
                forget(before)
            write_state(name, self.state)
            if not same:
                forget(before)
                kernel32.CloseHandle(self.reserved)
                self.reserved = reserved
        self._record("rename", name)
        with self.lock:
            window = self.window
        if window:
            window.put(NAMED + name.encode())
        return True

    def link(self, lot: str) -> None:
        """Write which item of the Brain the session is for."""
        with self.writing:
            if not self.closing:
                self.state.lot = lot
                write_state(self.name, self.state)

    def close(self) -> None:
        """Close the console as closing a window does, then insist."""
        self.closing = True
        self.console.close()
        if not self.console.ended(5):
            self.console.terminate()

    def serve(self, connection: PipeConnection) -> None:
        """Answer one connection, in its own thread, so that a silent one blocks nobody."""
        window = None
        try:
            welcome(connection, self.key)
            while True:
                message = connection.recv_bytes()
                kind, content = message[:1], message[1:]
                if kind == ATTACH:
                    window = self.attach(connection)
                elif kind == INPUT:
                    self.console.write(content)
                elif kind == SIZE:
                    self.resize(*json.loads(content))
                elif kind == INFO:
                    connection.send_bytes(json.dumps({"attached": self.window is not None}).encode())
                elif kind == READ:
                    connection.send_bytes(self.drawn(int(content)))
                elif kind == TYPE:
                    typed = json.loads(content)
                    self._record("typed", typed["by"], typed["text"])
                    self.console.write(typed["text"].encode())
                    connection.send_bytes(b"1")
                elif kind == DETACH:
                    self.detach()
                    connection.send_bytes(b"1")
                elif kind == RENAME:
                    connection.send_bytes(b"1" if self.rename(content.decode()) else b"")
                elif kind == LOT:
                    self.link(content.decode())
                    connection.send_bytes(b"1")
                elif kind == KILL:
                    self.close()
        except (OSError, EOFError, AuthenticationError):
            pass
        except Exception:
            traceback.print_exc()
        finally:
            if window:
                self.leave(window)
            connection.close()

    def accept(self) -> None:
        while True:
            try:
                connection = self.door.accept()
            except OSError:
                traceback.print_exc()
                time.sleep(0.1)
                continue
            threading.Thread(target=self.serve, args=(connection,), daemon=True).start()

    def run(self) -> None:
        """Until the shell ends."""
        write_state(self.name, self.state)
        threading.Thread(target=self.keep_written, daemon=True).start()
        threading.Thread(target=self.accept, daemon=True).start()
        code = self.console.wait()
        asked, stopping = self.closing, windows_is_stopping()
        self.console.close()
        self.drained.wait(5)
        self._record("close", code)
        if not self.closing:
            self.seen.wait(10)  # a shell that ends at once: let the first window come and see why
        with self.writing:
            self.closing = True  # nothing writes the file any more
            # Ask again: programs may be stopped a little before Windows says that it is stopping.
            if not lost_not_ended(self.state.shell, code, asked, stopping or windows_is_stopping()):
                forget(self.name)  # before the window hears of it, so that no one finds an ended session
        with self.lock:
            window = self.window
        if window:
            window.end(ENDED + str(code).encode())


def _reservation(name: str) -> str:
    """The name in Windows of the right to hold this session: one per folder of sessions, whatever the capitals."""
    text = os.path.normcase(str(sessions_dir() / name.lower()))
    return "Local\\shell-hub-" + hashlib.sha256(text.encode()).hexdigest()


def _reserve(name: str) -> int:
    reserved = take_name(_reservation(name))
    if not reserved:
        raise SystemExit(NAME_TAKEN)
    return reserved


def main() -> None:
    given = json.loads(os.environ.pop("HUB_SESSION_START"))
    for name in list(os.environ):
        # Left by the way this process was started: the shell must not see them.
        if name in ("HUB_START", "__PYVENV_LAUNCHER__") or name.startswith("_PYI_"):
            del os.environ[name]
    if getattr(sys, "frozen", False):
        # The programs of the session would look for their DLLs in the folder of the hub.
        kernel32.SetDllDirectoryW(None)
    sys.stdout = sys.stderr = open(given["log"], "w", encoding="utf-8", buffering=1)
    Session(given["name"], State(**given["state"]), given["cols"], given["rows"]).run()


if __name__ == "__main__":
    main()
