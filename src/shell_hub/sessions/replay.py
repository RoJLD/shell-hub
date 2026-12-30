"""What a new window must receive to show a session that was already running."""

from __future__ import annotations

import re

# Questions a console asks its window. Replayed, they would be answered again, and the answers typed in the shell.
QUERY = re.compile(rb"\x1b\[(?:[>=]?0?c|\??[56]n)")
MODE = re.compile(rb"\x1b\[\?([\d;]+)([hl])")
UNFINISHED = re.compile(rb"\x1b(?:\[[<-?]?[\d;]*)?$")
ANSWERS = {b"c": b"\x1b[?1;0c", b"5n": b"\x1b[0n", b"6n": b"\x1b[1;1R"}


class Replay:
    """The last `limit` bytes a console drew, and the modes set before them."""

    def __init__(self, limit: int = 256 * 1024):
        self.limit = limit
        self.total = 0  # bytes drawn since the session started
        self._kept = bytearray()
        self._modes: dict[bytes, bytes] = {}

    def add(self, data: bytes) -> None:
        self._kept += data
        self.total += len(data)
        if len(self._kept) > 2 * self.limit:
            # Cut at a line, never in the middle of a sequence or of a character.
            cut = self._kept.find(b"\n", len(self._kept) - self.limit) + 1 or len(self._kept) - self.limit
            for numbers, state in MODE.findall(bytes(self._kept[:cut])):
                for number in numbers.split(b";"):
                    self._modes[number] = state
            del self._kept[:cut]

    def _set(self) -> bytes:
        return b"".join(b"\x1b[?%b%b" % mode for mode in self._modes.items())

    def since(self, point: int) -> tuple[int, bytes]:
        """What was drawn after this many bytes, and where that starts: later than asked when it is no longer kept."""
        first = self.total - len(self._kept)
        if point < first:
            return first, self._set() + bytes(self._kept)
        return point, bytes(self._kept[point - first:])

    def bytes(self) -> bytes:
        return self._set() + QUERY.sub(b"", bytes(self._kept))


class Answering:
    """Answers the console's questions while no window is there to do it: it waits for them when it starts."""

    def __init__(self) -> None:
        self._tail = b""

    def answers(self, data: bytes) -> bytes:
        data = self._tail + data
        unfinished = UNFINISHED.search(data)
        self._tail = unfinished.group() if unfinished else b""
        found = (match.group() for match in QUERY.finditer(data))
        return b"".join(ANSWERS[b"c" if query.endswith(b"c") else query[-2:]] for query in found)
