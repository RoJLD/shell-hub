"""Keeps each command of a session, its exit code and its output, from the bytes the console draws.

The shell says where a command starts and ends (shell/session.ps1 and session.bash), in OSC sequences that carry the
mark of the session. A file shown with `cat` cannot invent a command: it does not know the mark.

    ESC ] 7734;<mark>;b;<base64> BEL         what was typed, from PowerShell
    ESC ] 7734;<mark>;e;<text> BEL           the same from bash, with `\\` and control characters written \\\\ and \\x0a
    ESC ] 7734;<mark>;n;<spaces>;<text> BEL  bash did not add the line to its history: this is the one before, and
                                             the prompt ends with that many spaces
    ESC ] 133;C;aid=<mark> BEL               its output starts
    ESC ] 133;D;<code>;aid=<mark> BEL        it ended
    ESC ] 7733;<mark>;<folder>;<venv> BEL    where the shell is, read by shells.py too

`feed` is called by the thread that reads the console, and only puts the bytes aside: another thread does the work.
"""

from __future__ import annotations

import base64
import re
import sqlite3
import sys
import threading
import time
import traceback
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar

from . import private
from .outputs import Outputs, keep_days, outputs_file
from .screen import Screen

T = TypeVar("T")

PATIENCE = 60.0  # seconds: a busy disk can hold the file for long, and nobody waits for this thread
WAITING = 32 * 1024 * 1024  # bytes put aside before some are dropped
EVERY = 10.0  # seconds between two looks at a command that goes on
PURGE_EVERY = 3600.0
# Its own output would be found by the next search.
_ITSELF = re.compile(r"(?:\S*[\\/])?hub(?:\.exe)?\s+output(?:\s|$)")
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
_ESCAPED = re.compile(r"\\(\\|x[0-9a-fA-F]{2})")


def unescape(text: str) -> str:
    text = _ESCAPED.sub(lambda m: "\\" if m[1] == "\\" else chr(int(m[1][1:], 16)), text)
    return _plain(text)


def _plain(text: str) -> str:
    """A pasted command can hold sequences: shown again, they would act on the terminal."""
    return _CONTROL.sub("", text.replace("\r\n", "\n").replace("\r", "\n"))


def _decoded(text: str) -> str:
    try:
        return base64.b64decode(text, validate=True).decode("utf-8", "replace")
    except ValueError:
        return ""


@dataclass
class _Typed:
    """What an agent typed, until the command it starts."""

    by: str
    lines: list[str]
    sure: bool = True  # it was typed at the prompt; else a program that ran may have read it


class Recorder:
    def __init__(self, name: str, session_id: str, command: list[str], cols: int, rows: int, mark: str, *,
                 path: Path | None = None):
        self.name, self.session_id, self.shell = name, session_id, command
        self._mark = mark
        self._path = path or outputs_file()
        self._folder = ""
        self._typed: str | None = None
        self._agent: _Typed | None = None
        self._running: int | None = None  # the row of the command that runs
        self._secret = False  # its output must not be kept
        self._drawn = False  # something came since the last look
        self._look = 0.0
        self._screen = Screen(cols, rows, self._osc)
        self._waiting: list[bytes | str | tuple[int, int] | _Typed] = []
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

    def rename(self, name: str) -> None:
        if not self._thread:
            return
        with self._wake:
            self._waiting.append(name)
            self._wake.notify()

    def typed(self, by: str, text: str = "") -> None:
        """An agent is about to type this text: when it ends a line, the command that starts next is its own.

        Say it before the text goes to the console. The text serves when the shell does not tell the command.
        """
        by = " ".join("".join(c if c.isprintable() else " " for c in by).split())[:40]
        if not self._thread or not by or text and not re.search(r"[\r\n]", text):
            return
        lines = [line.strip() for line in _plain(text).split("\n") if line.strip()]
        with self._wake:
            self._waiting.append(_Typed(by, lines))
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
            self._outputs = Outputs(self._path, PATIENCE)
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

    def _try(self, write: Callable[..., T], *what: object) -> T | None:
        """Write, or lose this alone when the file stays held by another: the commands to come are still worth it."""
        try:
            return write(*what)
        except sqlite3.OperationalError as exc:
            if "locked" not in str(exc):
                raise
            traceback.print_exc(file=sys.stderr)
            return None

    def _follow(self) -> None:
        purge = 0.0
        while True:
            now = time.monotonic()
            if now >= purge:
                self._try(self._outputs.purge, self._days)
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
                elif isinstance(item, str):
                    self.name = item
                    self._try(self._outputs.rename, self.session_id, item)
                elif isinstance(item, _Typed):
                    item.sure = self._running is None
                    self._agent = item
                else:
                    self._drawn = True
                    self._screen.feed(item)
            if closing and not waiting:
                if self._running is not None:
                    self._ended(self._code)
                self._try(self._outputs.close_session, self.session_id)
                return
            now = time.monotonic()
            if self._running is not None and self._drawn and now >= self._look:
                self._keep(ended=False)
                self._look = now + max(EVERY, 50 * (time.monotonic() - now))

    def _osc(self, text: str) -> None:
        kind, *parts = text.split(";")
        if kind == "7734" and len(parts) >= 3 and parts[0] == self._mark:
            self._typed = self._command(parts[1], ";".join(parts[2:]))
        elif kind == "7733" and len(parts) == 3 and parts[0] == self._mark:
            self._folder = _CONTROL.sub("", _decoded(parts[1]))
        elif kind == "133" and len(parts) >= 2 and parts[-1] == f"aid={self._mark}":
            mark, *options = parts
            if mark == "C":
                self._started()
            elif mark == "D" and self._running is not None:
                code = options[0]
                self._ended(int(code) if re.fullmatch(r"-?\d{1,10}", code) else None)

    def _command(self, how: str, text: str) -> str | None:
        if how == "b":
            return _plain(_decoded(text))
        if how == "e":
            return unescape(text)
        # Left out of the history: because it starts with a space, or because it is the same as the one before?
        spaces, _, before = text.partition(";")
        before = unescape(before)
        line = self._screen.line_before()
        prompt = line.removesuffix(before)
        if not before or len(prompt) == len(line) or len(prompt) - len(prompt.rstrip(" ")) > int(spaces or 0):
            return None
        return before

    def _started(self) -> None:
        if self._running is not None:  # its end was not seen
            self._ended(None)
        typed, self._typed = self._typed, None
        agent, typed = self._whose(typed or "")
        # A space first says « do not remember this », as in the history of bash and zsh. An agent has no say in it.
        if not typed.strip() or not agent and (typed[0] == " " or _ITSELF.match(typed)):
            return
        typed = typed.strip()
        unsafe = private.looks_secret(typed)
        self._secret = unsafe or private.shows_secrets(typed)
        self._running = self._try(
            self._outputs.start, self.name, self.session_id, private.HIDDEN if unsafe else typed, self._folder, time.time(),
            agent)
        if self._running is None:
            return
        self._look = time.monotonic() + EVERY
        self._screen.begin()

    def _whose(self, typed: str) -> tuple[str, str]:
        """The agent that ran this command, "" for the person, and the command."""
        given, self._agent = self._agent, None
        if not given:
            return "", typed
        line = typed.strip()
        if line in given.lines:
            rest = given.lines[given.lines.index(line) + 1:]
        elif given.sure:
            rest = given.lines[1:]
        else:
            return "", typed
        if rest:  # several lines at once: each may be a command
            self._agent = _Typed(given.by, rest, sure=False)
        return given.by, typed or (given.lines[0] if given.lines else "")

    def _keep(self, ended: bool) -> None:
        assert self._running is not None
        self._drawn = False
        written = self._screen.written()
        if not ended and written.lines:
            written.lines.pop()  # maybe half drawn: half a token is not told from a word
        if self._secret:
            count = len(written.lines) + written.lost
            self._try(self._outputs.write, self._running, [private.HIDDEN] if count else [], count)
            return
        if written.lost:
            head, hidden = private.hide(written.lines[:written.head], self._screen.cols)
            tail, more = private.hide(written.lines[written.head:], self._screen.cols)
            self._try(self._outputs.write, self._running, head + tail, hidden + more, written.lost, len(head))
        else:
            lines, hidden = private.hide(written.lines, self._screen.cols)
            self._try(self._outputs.write, self._running, lines, hidden)

    def _ended(self, code: int | None) -> None:
        assert self._running is not None
        self._keep(ended=True)
        self._try(self._outputs.finish, self._running, time.time(), code)
        self._running = None
        self._screen.end()
