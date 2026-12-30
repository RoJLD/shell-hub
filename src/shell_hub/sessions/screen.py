"""The lines a console shows, worked out from the bytes it draws.

A console does not send lines of text: it moves a cursor, erases, overwrites (a progress bar), cuts what is wider than
the window. To keep what a command wrote as it was read, the drawing is done again here, without colours.
"""

from __future__ import annotations

import codecs
import re
import unicodedata
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

# Kept of one command, in characters: its beginning, and more of its end, where the errors are.
HEAD, TAIL = 100_000, 400_000
# A sequence that never ends is given up after this many characters.
LONGEST_SEQUENCE = 256 * 1024
FILLER = "\0"  # the second cell of a wide character

TOKEN = re.compile(
    r"(?P<text>[^\x00-\x1f\x7f-\x9f]+)"
    r"|\x1b\[(?P<private>[<-?]?)(?P<numbers>[\d;:]*)[ -/]*(?P<csi>[@-~])"
    r"|\x1b\](?P<osc>[^\x07\x1b]*)(?:\x07|\x1b\\)"
    r"|\x1b[PX^_][^\x1b]*\x1b\\"  # other strings: nothing to draw
    r"|\x1b[ -/]+[0-~]"  # character sets
    r"|\x1b(?P<escape>[0-OQ-WYZ`-~])"
    r"|(?P<control>[\x00-\x1a\x1c-\x1f\x7f-\x9f])")
UNFINISHED = re.compile(r"\x1b(?:\[[<-?]?[\d;:]*[ -/]*|\][^\x07\x1b]*\x1b?|[PX^_][^\x1b]*\x1b?|[ -/]*)$")


@dataclass
class Row:
    text: str = ""
    goes_on: bool = False  # its line continues on the next row


def width(char: str) -> int:
    if unicodedata.category(char) in ("Mn", "Me", "Cf"):
        return 0
    return 2 if unicodedata.east_asian_width(char) in "WF" else 1


class Kept:
    """The rows of one command that left the screen: the first ones, the last ones, and how many are lost between."""

    def __init__(self) -> None:
        self.head: list[Row] = []
        self.tail: deque[Row] = deque()
        self.lost = 0
        self._head = self._tail = 0

    def add(self, row: Row) -> None:
        size = len(row.text) + 1
        if self._head < HEAD:
            self.head.append(row)
            self._head += size
            return
        self.tail.append(row)
        self._tail += size
        while self._tail > TAIL:
            self._tail -= len(self.tail.popleft().text) + 1
            self.lost += 1


@dataclass
class Written:
    """What a command wrote. `lost` lines are missing after the first `head` ones."""

    lines: list[str]
    head: int = 0
    lost: int = 0


def _joined(rows: list[Row]) -> list[str]:
    """The lines as written, those cut by the width of the window put back in one piece."""
    lines: list[str] = []
    parts: list[str] = []
    for row in rows:
        parts.append(row.text)
        if not row.goes_on:
            lines.append("".join(parts).replace(FILLER, "").rstrip())
            parts = []
    if parts:
        lines.append("".join(parts).replace(FILLER, "").rstrip())
    return lines


def _trimmed(lines: list[str]) -> list[str]:
    while lines and not lines[-1]:
        lines.pop()
    return lines


class Screen:
    """Feed it what the console draws; `on_osc` gets the text of each OSC sequence when the drawing reaches it."""

    def __init__(self, cols: int, rows: int, on_osc: Callable[[str], None] = lambda text: None):
        self.cols, self.height = max(cols, 1), max(rows, 1)
        self.on_osc = on_osc
        self.rows = [Row() for _ in range(self.height)]
        self.x = self.y = 0
        self._top, self._bottom = 0, self.height - 1  # what scrolls
        self._saved = (0, 0)
        self._main: tuple[list[Row], int, int] | None = None  # set aside while a program has the whole screen
        self._gone = 0  # rows that left by the top
        self._start: int | None = None  # where the command began, counted from the first row ever
        self._late: int | None = None  # the row of a command whose line is not all drawn
        self._kept = Kept()
        self._decode = codecs.getincrementaldecoder("utf-8")("replace").decode
        self._rest = ""

    # --- What a command wrote ---

    def begin(self) -> None:
        """The output starts here, or on the next line if the cursor is still behind what was typed: an old console
        under load says that the command starts before it has drawn the end of its line."""
        self._start = self._gone + self.y
        self._late = self._start if self.x else None
        self._kept = Kept()

    def _begin_late(self) -> None:
        if self._late is not None and self._gone + self.y > self._late:
            self._start = self._gone + self.y
            self._late = None
            self._kept = Kept()

    def written(self) -> Written:
        """The output since `begin`, up to the cursor."""
        if self._start is None:
            return Written([])
        rows, y, x = self.rows, self.y, self.x
        if self._main:
            rows, y, x = self._main
        first = max(0, self._start - self._gone)
        seen = rows[first:y + 1] if x else rows[first:y]
        head = _joined(self._kept.head)
        if self._kept.lost:
            tail = _joined([*self._kept.tail, *seen])
        else:
            head, tail = [], _joined([*self._kept.head, *self._kept.tail, *seen])
        lines = head + tail
        while lines and not lines[-1]:
            lines.pop()
        return Written(lines, len(head), self._kept.lost)

    @property
    def begins_late(self) -> bool:
        """Is the cursor still on the row where `begin` found it, behind something already written?"""
        return self._late is not None

    @property
    def taken(self) -> bool:
        """Does a program such as vim or less have the whole screen?"""
        return self._main is not None

    def below(self) -> list[str]:
        """What is drawn after what `written` gives, under the cursor: the rest of a menu, say."""
        return _trimmed(_joined(self.rows[self.y + 1 if self.x else self.y:]))

    def shown(self) -> list[str]:
        """The whole screen."""
        return _trimmed(_joined(self.rows))

    def line_before(self) -> str:
        """The line above the cursor, whole even if the window cut it."""
        first = last = self.y - 1
        while first > 0 and self.rows[first - 1].goes_on:
            first -= 1
        return _joined(self.rows[first:last + 1])[-1] if last >= 0 else ""

    def end(self) -> None:
        self._start = self._late = None
        self._kept = Kept()

    def resize(self, cols: int, rows: int) -> None:
        """The console draws its screen again after this: only the place of the cursor matters."""
        self.cols, rows = max(cols, 1), max(rows, 1)
        while len(self.rows) > rows:
            if self.y < len(self.rows) - 1:
                self.rows.pop()
            else:
                self._leave(self.rows.pop(0))
                self.y -= 1
        self.rows += [Row() for _ in range(rows - len(self.rows))]
        self.height = rows
        self._top, self._bottom = 0, rows - 1
        self.x = min(self.x, self.cols)

    # --- Drawing ---

    def feed(self, data: bytes) -> None:
        text = self._rest + self._decode(data)
        self._rest = ""
        at, end = 0, len(text)
        while at < end:
            token = TOKEN.match(text, at)
            if not token:
                if UNFINISHED.match(text, at) and end - at < LONGEST_SEQUENCE:
                    self._rest = text[at:]
                    return
                at += 1  # an escape that means nothing: what follows is drawn
                continue
            at = token.end()
            kind = token.lastgroup
            if kind == "text":
                self._text(token["text"])
            elif kind == "control":
                self._control(token["control"])
            elif kind == "csi":
                self._sequence(token["private"], token["numbers"], token["csi"])
            elif kind == "osc":
                self.on_osc(token["osc"])
            elif kind == "escape":
                self._escape(token["escape"])

    def _text(self, text: str) -> None:
        if text.isascii():
            while text:
                if self.x >= self.cols:
                    self._wrap()
                room = self.cols - self.x
                self._put(text[:room], min(room, len(text)))
                text = text[room:]
            return
        for char in text:
            wide = width(char)
            if wide == 0:
                self._combine(char)
                continue
            if self.x + wide > self.cols:
                self._wrap()
            self._put(char + FILLER if wide == 2 else char, wide)

    def _put(self, text: str, cells: int) -> None:
        row = self.rows[self.y]
        old = row.text
        if len(old) == self.x:
            row.text = old + text
        elif len(old) < self.x:
            row.text = old.ljust(self.x) + text
        else:
            row.text = old[:self.x] + text + old[self.x + cells:]
        self.x += cells
        if self.x < self.cols:
            row.goes_on = False

    def _combine(self, char: str) -> None:
        """An accent sent after its letter."""
        row = self.rows[self.y]
        if 0 < self.x <= len(row.text):
            whole = unicodedata.normalize("NFC", row.text[self.x - 1] + char)
            if len(whole) == 1:
                row.text = row.text[:self.x - 1] + whole + row.text[self.x:]

    def _wrap(self) -> None:
        self.rows[self.y].goes_on = True
        self.x = 0
        self._down()

    def _leave(self, row: Row) -> None:
        """A row goes out by the top of the screen."""
        if self._main:
            return
        if self._start is not None and self._gone >= self._start:
            self._kept.add(row)
        self._gone += 1

    def _down(self) -> None:
        if self.y == self._bottom:
            row = self.rows.pop(self._top)
            if self._top == 0:
                self._leave(row)
            self.rows.insert(self._bottom, Row())
        elif self.y < self.height - 1:
            self.y += 1

    def _up(self) -> None:
        if self.y == self._top:
            self.rows.pop(self._bottom)
            self.rows.insert(self._top, Row())
        elif self.y:
            self.y -= 1

    def _control(self, char: str) -> None:
        if char == "\n" or char == "\v" or char == "\f":
            self._down()
            self._begin_late()
        elif char == "\r":
            self.x = 0
        elif char == "\b":
            self.x = max(0, min(self.x, self.cols - 1) - 1)
        elif char == "\t":
            self.x = min(self.cols - 1, (self.x // 8 + 1) * 8)

    def _escape(self, char: str) -> None:
        if char == "7":
            self._saved = (self.x, self.y)
        elif char == "8":
            self._move(*self._saved)
        elif char == "D":
            self._down()
        elif char == "E":
            self.x = 0
            self._down()
        elif char == "M":
            self._up()
        elif char == "c":
            self._other_screen(False)
            self._erase_screen(2)
            self._top, self._bottom = 0, self.height - 1
            self._move(0, 0)

    def _move(self, x: int, y: int) -> None:
        self.x = max(0, min(x, self.cols - 1))
        self.y = max(0, min(y, self.height - 1))

    def _sequence(self, private: str, numbers: str, final: str) -> None:
        values = [int(part) if part.isdecimal() else 0 for part in numbers.split(";")] if numbers else []
        if private:
            if private == "?" and final in "hl" and {47, 1047, 1049} & set(values):
                self._other_screen(final == "h")
            return
        first = values[0] if values else 0
        count = min(max(first, 1), 10_000)
        row = self.rows[self.y]
        if final == "m":
            return
        if final in "Hf":
            self._move((values[1] if len(values) > 1 else 1) - 1, first - 1)
            if self.x == 0:
                self._begin_late()
        elif final == "A":
            self._move(self.x, max(self.y - count, self._top if self.y >= self._top else 0))
        elif final in "Be":
            self._move(self.x, min(self.y + count, self._bottom if self.y <= self._bottom else self.height))
        elif final in "Ca":
            self._move(self.x + count, self.y)
        elif final == "D":
            self._move(min(self.x, self.cols - 1) - count, self.y)
        elif final == "E":
            self._move(0, self.y + count)
        elif final == "F":
            self._move(0, self.y - count)
        elif final in "G`":
            self._move(count - 1, self.y)
        elif final == "d":
            self._move(self.x, count - 1)
        elif final == "K":
            self._erase_row(first)
        elif final == "J":
            self._erase_screen(first)
        elif final == "X":
            if len(row.text) > self.x:
                row.text = row.text[:self.x] + " " * min(count, self.cols - self.x) + row.text[self.x + count:]
        elif final == "P":
            row.text = row.text[:self.x] + row.text[self.x + count:]
        elif final == "@":
            if len(row.text) > self.x:
                row.text = (row.text[:self.x] + " " * min(count, self.cols) + row.text[self.x:])[:self.cols]
        elif final in "LM" and self._top <= self.y <= self._bottom:
            out, in_ = (self._bottom, self.y) if final == "L" else (self.y, self._bottom)
            for _ in range(min(count, self.height)):
                self.rows.pop(out)
                self.rows.insert(in_, Row())
            self.x = 0
        elif final in "ST":
            x, y = self.x, self.y
            self.y = self._bottom if final == "S" else self._top
            for _ in range(min(count, self.height)):
                self._down() if final == "S" else self._up()
            self.x, self.y = x, y
        elif final == "r":
            bottom = values[1] if len(values) > 1 and values[1] else self.height
            top, bottom = max(first, 1) - 1, min(bottom, self.height) - 1
            if top < bottom:
                self._top, self._bottom = top, bottom
                self._move(0, 0)
        elif final == "s":
            self._saved = (self.x, self.y)
        elif final == "u":
            self._move(*self._saved)

    def _erase_row(self, what: int) -> None:
        row = self.rows[self.y]
        if what == 0:
            row.text = row.text[:self.x]
            row.goes_on = False
        elif what == 1:
            row.text = " " * (self.x + 1) + row.text[self.x + 1:]
        else:
            self.rows[self.y] = Row()

    def _erase_screen(self, what: int) -> None:
        if what == 3:  # what left the screen
            self._kept = Kept()
            return
        self._erase_row(what)
        if what == 0:
            erased = range(self.y + 1, self.height)
        else:
            erased = range(self.y if what == 1 else self.height)
        for y in erased:
            self.rows[y] = Row()
        if what == 2 and self._start is not None and not self._main:
            self._start = min(self._start, self._gone)  # nothing older is left: the command has the screen

    def _other_screen(self, enter: bool) -> None:
        """vim, less and others draw on a second screen, and leave the first one as it was."""
        if enter and not self._main:
            self._main = (self.rows, self.y, self.x)
            self.rows = [Row() for _ in range(self.height)]
        elif not enter and self._main:
            self.rows, y, x = self._main
            self._main = None
            self.rows += [Row() for _ in range(self.height - len(self.rows))]
            while len(self.rows) > self.height:
                self._leave(self.rows.pop(0))
                y -= 1
            self._move(0, y)
            self.x = min(x, self.cols)
        self._top, self._bottom = 0, self.height - 1
