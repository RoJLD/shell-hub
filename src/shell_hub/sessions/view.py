"""What a session shows, as text an agent can read, worked out from the bytes its console drew.

The marks of the shell (see record.py) tell the commands apart. What may hold a secret is left out, as it is from
`hub output`: an agent sends what it reads to its model.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import private
from .record import _decoded, unescape
from .screen import Screen


@dataclass
class Command:
    """One command seen in the session. `code` is None while it runs, and when the shell did not say it."""

    typed: str = ""
    secret: bool = False  # nothing of what it writes may be read
    ended: bool = False
    code: int | None = None
    lines: list[str] = field(default_factory=list)
    lost: int = 0  # lines missing after the first `head` ones
    head: int = 0


class View:
    """Feed it what was drawn, in order; it can be read at any time."""

    def __init__(self, cols: int, rows: int, mark: str):
        self._mark = mark
        self._screen = Screen(cols, rows, self._osc)
        self._before: list[str] = []  # what is over, secrets left out
        self._unsafe: set[str] = set()  # lines of secret commands: a console draws its screen again at times
        self._typed = ""
        self._started_on = ""  # what was already on the row where this part begins
        self._gap = False  # some bytes are missing since the last prompt
        self.commands: list[Command] = []
        self.running: Command | None = None
        self.ready = False  # the shell waits for a command
        self._begin()

    def resize(self, cols: int, rows: int) -> None:
        if (cols, rows) != (self._screen.cols, self._screen.height):
            self._screen.resize(cols, rows)

    def feed(self, data: bytes, gap: bool = False) -> None:
        self._gap = self._gap or gap
        self._screen.feed(data)

    def text(self) -> list[str]:
        """All that is still known of the session, up to what is on its screen now."""
        now = self._safe(self._part(), self.running)
        if self._screen.taken:
            now = self._safe(self._screen.shown(), self.running)
        return [*self._before, *now]

    def output(self, command: Command) -> list[str]:
        """What a command wrote, or has written so far."""
        if command is not self.running:
            return command.lines
        lines = self._screen.shown() if self._screen.taken else self._part(command)
        return self._safe(lines, command)

    # --- The parts ---

    def _begin(self) -> None:
        row = self._screen.rows[self._screen.y]
        self._started_on = row.text if self._screen.x else ""
        self._screen.begin()

    def _part(self, command: Command | None = None) -> list[str]:
        """What was drawn since the last mark."""
        written = self._screen.written()
        lines = written.lines
        if command:
            command.lost, command.head = written.lost, written.head
        if self._started_on and self._screen.begins_late and lines:
            lines[0] = lines[0].removeprefix(self._started_on)
        if not self._screen.taken and (under := self._screen.below()):
            lines = [*lines, *under]
        return lines

    def _safe(self, lines: list[str], command: Command | None) -> list[str]:
        if command and command.secret:
            self._unsafe.update(line.strip() for line in lines if len(line.strip()) >= 6)
            return [private.HIDDEN] if lines else []
        lines = [private.HIDDEN if line.strip() in self._unsafe else line for line in lines]
        return private.hide(lines, self._screen.cols)[0]

    # --- The marks ---

    def _osc(self, text: str) -> None:
        kind, *parts = text.split(";")
        if kind == "7734" and len(parts) >= 3 and parts[0] == self._mark:
            self._typed = _typed(parts[1], ";".join(parts[2:]))
        elif kind == "7733" and len(parts) == 3 and parts[0] == self._mark:
            self.ready = self.running is None
        elif kind == "133" and len(parts) >= 2 and parts[-1] == f"aid={self._mark}":
            if parts[0] == "C":
                self._starts()
            elif parts[0] == "D":
                self._ends(int(parts[1]) if re.fullmatch(r"-?\d{1,10}", parts[1]) else None)

    def _starts(self) -> None:
        if self.running:  # its end was not seen
            self._ends(None)
        # bash does not say what it leaves out of its history: the line on the screen does.
        secret = any(private.shows_secrets(line) or private.looks_secret(line)
                     for line in (self._typed, self._screen.line_before()))
        self._before += self._safe(self._part(), None)
        self.running = Command(self._typed, secret)
        self.commands.append(self.running)
        self._typed = ""
        self.ready = False
        self._begin()

    def _ends(self, code: int | None) -> None:
        if not self.running and self._gap:
            self.running = Command()  # it started in what is missing
            self.commands.append(self.running)
        if command := self.running:
            command.lines = self._safe(self._part(command), command)
            command.ended, command.code = True, code
            self._before += command.lines
            self.running = None
            self._begin()
        self._gap = False
        self.ready = True


def _typed(how: str, text: str) -> str:
    if how == "b":
        return _decoded(text)
    return unescape(text if how == "e" else text.partition(";")[2])
