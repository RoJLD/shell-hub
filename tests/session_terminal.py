"""A terminal window for the tests of sessions: it draws a program with pyte, types in it, and can be closed at any time."""

from __future__ import annotations

import threading
import time

import pyte

from shell_hub.sessions.conpty import PseudoConsole


class Screen(pyte.Screen):
    def select_graphic_rendition(self, *attributes: int, private: bool = False) -> None:
        """pyte 0.8 stops on the private form, which vim sends."""
        if not private:
            super().select_graphic_rendition(*attributes)


class Terminal:
    """What Windows Terminal is for a tab: it holds the pseudoconsole, so closing it is closing the tab."""

    def __init__(self, argv: list[str], cols: int = 100, rows: int = 30):
        self.screen = Screen(cols, rows)
        self.stream = pyte.ByteStream(self.screen)
        self.raw = b""
        self.arrived = threading.Event()
        self.lock = threading.Lock()
        self.console = PseudoConsole(argv, cols, rows)
        self.screen.write_process_input = lambda text: self.console.write(text.encode())  # answers its questions
        self.drawing = threading.Thread(target=self._draw, daemon=True)
        self.drawing.start()

    def _draw(self) -> None:
        while data := self.console.read():
            with self.lock:
                self.raw += data
                self.stream.feed(data)
            self.arrived.set()

    def type(self, text: str) -> None:
        self.console.write(text.encode())

    def lines(self) -> list[str]:
        with self.lock:
            return [line.rstrip() for line in self.screen.display]

    def text(self) -> str:
        return "\n".join(self.lines()).rstrip()

    def wait_for(self, text: str, seconds: float = 60) -> None:
        deadline = time.monotonic() + seconds
        while text not in self.text():
            if time.monotonic() > deadline:
                raise AssertionError(f"{text!r} never came. The screen:\n{self.text()}")
            time.sleep(0.02)

    def settle(self, quiet: float = 0.7) -> None:
        """Wait until nothing is drawn any more."""
        time.sleep(quiet)
        while self.arrived.is_set():
            self.arrived.clear()
            time.sleep(quiet)

    def close(self) -> None:
        self.console.close()
        self.drawing.join(10)
