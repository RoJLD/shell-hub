"""Keeps each command of a session, its exit code and its output, from the bytes the console draws.

The shell says where a command starts and ends with OSC marks, that terminals ignore or use for themselves:

    ESC ] 633;E;<command> BEL    what was typed, `\\`, `;` and control characters written \\\\, \\x3b, \\x0a
    ESC ] 133;C;aid=hub BEL      its output starts
    ESC ] 133;D;<code>;aid=hub BEL    it ended
    ESC ] 9;9;<folder> BEL       the current folder

`aid=hub` tells these marks from those a profile may already send for its terminal.

`feed` is called by the thread that reads the console, and only puts the bytes aside: another thread does the work.
"""

from __future__ import annotations

import re
import sys
import threading
import time
import traceback
from pathlib import Path

from . import private
from .outputs import Outputs, keep_days, outputs_file
from .screen import Screen

OURS = "aid=hub"
WAITING = 32 * 1024 * 1024  # bytes put aside before some are dropped
EVERY = 10.0  # seconds between two looks at a command that goes on
PURGE_EVERY = 3600.0
# Its own output would be found by the next search.
_ITSELF = re.compile(r"(?:\S*[\\/])?hub(?:\.exe)?\s+output(?:\s|$)")
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
_ESCAPED = re.compile(r"\\(\\|x[0-9a-fA-F]{2})")


def unescape(text: str) -> str:
    text = _ESCAPED.sub(lambda m: "\\" if m[1] == "\\" else chr(int(m[1][1:], 16)), text)
    # A pasted command can hold sequences: shown again, they would act on the terminal.
    return _CONTROL.sub("", text.replace("\r\n", "\n").replace("\r", "\n"))


class Recorder:
    def __init__(self, name: str, session_id: str, command: list[str], cols: int, rows: int, *,
                 path: Path | None = None):
        self.name, self.session_id, self.shell = name, session_id, command
        self._path = path or outputs_file()
        self._folder = ""
        self._typed: str | None = None
        self._running: int | None = None  # the row of the command that runs
        self._secret = False  # its output must not be kept
        self._drawn = False  # something came since the last look
        self._look = 0.0
        self._screen = Screen(cols, rows, self._osc)
        self._waiting: list[bytes | tuple[int, int]] = []
        self._size = 0
        self._closing = False
        self._code: int | None = None
        self._wake = threading.Condition()
        self._thread: threading.Thread | None = None
        self._days = keep_days()
        if self._days:
            self._thread = threading.Thread(target=self._work, name="recorder", daemon=True)
            self._thread.start()

    # --- Called by the session ---

    def feed(self, data: bytes) -> None:
        if not self._thread:
            return
        with self._wake:
            if self._size < WAITING:  # else a flood faster than this thread: its middle is lost
                self._waiting.append(data)
                self._size += len(data)
                self._wake.notify()

    def resize(self, cols: int, rows: int) -> None:
        if not self._thread:
            return
        with self._wake:
            self._waiting.append((cols, rows))
            self._wake.notify()

    def close(self, code: int | None = None) -> None:
        """The session ended. `code` is that of the shell; it is also that of the command that ended it."""
        thread = self._thread
        if not thread:
            return
        with self._wake:
            self._closing, self._code = True, code
            self._wake.notify()
        thread.join(2)

    # --- The thread ---

    def _work(self) -> None:
        try:
            self._outputs = Outputs(self._path)
            try:
                self._follow()
            finally:
                self._outputs.close()
        except Exception:
            # The session matters more than its record: it goes on without it.
            traceback.print_exc(file=sys.stderr)
            with self._wake:
                self._thread = None
                self._waiting.clear()

    def _follow(self) -> None:
        purge = 0.0
        while True:
            now = time.monotonic()
            if now >= purge:
                self._outputs.purge(self._days)
                purge = now + PURGE_EVERY
            with self._wake:
                if not self._waiting and not self._closing:
                    pause = purge - now
                    if self._running is not None and self._drawn:
                        pause = min(pause, self._look - now)
                    self._wake.wait(max(0.01, pause))
                waiting, self._waiting, self._size = self._waiting, [], 0
                closing = self._closing
            for item in waiting:
                if isinstance(item, tuple):
                    self._screen.resize(*item)
                else:
                    self._drawn = True
                    self._screen.feed(item)
            if closing and not waiting:
                if self._running is not None:
                    self._ended(self._code)
                self._outputs.close_session(self.session_id)
                return
            now = time.monotonic()
            if self._running is not None and self._drawn and now >= self._look:
                self._keep(ended=False)
                self._look = now + max(EVERY, 50 * (time.monotonic() - now))

    def _osc(self, text: str) -> None:
        kind, _, rest = text.partition(";")
        if kind == "633" and rest.startswith("E;"):
            self._typed = unescape(rest[2:])
        elif kind == "9" and rest.startswith("9;"):
            self._folder = _CONTROL.sub("", rest[2:]).strip('"')
        elif kind == "133":
            mark, *options = rest.split(";")
            if OURS not in options:
                return
            if mark == "C":
                self._started()
            elif mark == "D" and self._running is not None:
                code = options[0]
                self._ended(int(code) if re.fullmatch(r"-?\d{1,10}", code) else None)

    def _started(self) -> None:
        if self._running is not None:  # its end was not seen
            self._ended(None)
        typed, self._typed = self._typed, None
        # A space first says « do not remember this », as in the history of bash and zsh.
        if not typed or not typed.strip() or typed[0] == " " or _ITSELF.match(typed):
            return
        typed = typed.strip()
        unsafe = private.looks_secret(typed)
        self._secret = unsafe or private.shows_secrets(typed)
        self._running = self._outputs.start(
            self.name, self.session_id, private.HIDDEN if unsafe else typed, self._folder, time.time())
        self._look = time.monotonic() + EVERY
        self._screen.begin()

    def _keep(self, ended: bool) -> None:
        assert self._running is not None
        self._drawn = False
        written = self._screen.written()
        if not ended and written.lines:
            written.lines.pop()  # maybe half drawn: half a token is not told from a word
        if self._secret:
            count = len(written.lines) + written.lost
            self._outputs.write(self._running, [private.HIDDEN] if count else [], count)
            return
        if written.lost:
            head, hidden = private.hide(written.lines[:written.head], self._screen.cols)
            tail, more = private.hide(written.lines[written.head:], self._screen.cols)
            self._outputs.write(self._running, head + tail, hidden + more, written.lost, len(head))
        else:
            lines, hidden = private.hide(written.lines, self._screen.cols)
            self._outputs.write(self._running, lines, hidden)

    def _ended(self, code: int | None) -> None:
        assert self._running is not None
        self._keep(ended=True)
        self._outputs.finish(self._running, time.time(), code)
        self._running = None
        self._screen.end()
