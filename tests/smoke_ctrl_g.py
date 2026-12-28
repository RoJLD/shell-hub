"""Ctrl+G in a real terminal of Windows, with the keys a person would type.

    python tests/smoke_ctrl_g.py --load 'eval "$(hub shell-init bash)"' -- "C:/Program Files/Git/bin/bash.exe" -i

Python for Windows opens a console (ConPTY, the one of Windows Terminal; needs pywinpty). The Python of MSYS2 opens
the kind of terminal Git Bash has in its own window (mintty). tests/test_binding_pty.py does the same for Linux and
macOS. The shell must find `hub`, and a store with the recipe that `--recipe` writes.
"""

from __future__ import annotations

import argparse
import os
import queue
import re
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path

# The same text in bash and in PowerShell. What it prints is not in the command: seeing it means the command ran.
COMMAND = 'echo "zz$((40+2))"'
CMD = "echo zz^42"  # the same for cmd, where ^ is not printed
RECIPE = f"- id: say-mark\n  intent: zzmarker unique words\n  variants:\n    any: '{COMMAND}'\n    cmd: {CMD}\n"
CODES = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b[=>()][0-9A-Z]?")


def console(argv: list[str]) -> tuple[Callable[[], str], Callable[[str], object], Callable[[], object]]:
    if sys.platform == "win32":
        from winpty import PtyProcess

        process = PtyProcess.spawn(argv, dimensions=(40, 150))
        return lambda: process.read(65536), process.write, lambda: process.terminate(force=True)
    import fcntl
    import pty
    import struct
    import termios

    pid, fd = pty.fork()
    if pid == 0:
        os.execvp(argv[0], argv)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 150, 0, 0))
    return (lambda: os.read(fd, 65536).decode("utf-8", "replace"), lambda keys: os.write(fd, keys.encode()),
            lambda: os.kill(pid, 9))


class Terminal:
    def __init__(self, argv: list[str]) -> None:
        self.read, self.send, self.close = console(argv)
        self.seen = ""
        self.came: queue.Queue[str] = queue.Queue()
        threading.Thread(target=self._follow, daemon=True).start()

    def _follow(self) -> None:
        try:
            while True:
                self.came.put(self.read())
        except (OSError, EOFError):
            pass

    def listen(self, seconds: float) -> None:
        end = time.time() + seconds
        while (left := end - time.time()) > 0:
            try:
                text = self.came.get(timeout=left)
            except queue.Empty:
                return
            self.seen += text
            if "\x1b[6n" in text:  # a program asks where the cursor is
                self.send("\x1b[1;1R")

    def text(self, start: int = 0) -> str:
        return CODES.sub("", self.seen[start:])

    def wait_for(self, words: str, start: int, seconds: float) -> None:
        end = time.time() + seconds
        while words not in self.text(start):
            if time.time() > end:
                raise AssertionError(f"{words!r} was not seen after {seconds} s")
            self.listen(0.3)


def walk(term: Terminal, load: str, wait: float, in_cmd: bool) -> None:
    placed, ready = (CMD[5:], "echo rea^dy") if in_cmd else (COMMAND[6:16], "echo rea''dy")
    term.listen(wait)
    term.send(load + "\r")
    term.listen(wait)
    term.send(ready + "\r")
    term.wait_for("ready", 0, 60)
    term.listen(1)
    opened = len(term.seen)
    term.send("zzmarker")
    term.listen(1)
    term.send("\x07")  # Ctrl+G
    term.wait_for("hub>", opened, 30)  # the prompt of the three ways to choose
    term.wait_for("zzmarker unique", opened, 10)
    term.listen(1)
    listed = "number (1-" in term.text(opened)
    built_in = "[say-mark]" in term.text(opened)
    print("the numbered list opened" if listed else "the picker opened" if built_in else "fzf opened")
    chosen = len(term.seen)
    term.send("1\r" if listed else "\r")
    term.wait_for(placed, chosen, 30)
    term.listen(3)
    assert "zz42" not in term.text(chosen), "the command ran before Enter was pressed"
    print("the command is on the line and has not run")
    term.send("\r")
    term.wait_for("zz42", chosen, 30)
    print("Enter ran it")


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--recipe", type=Path, help="only write the recipe to this file")
    parser.add_argument("--load", help="the line that loads the key binding")
    parser.add_argument("--wait", type=float, default=4, help="seconds given to the shell to start and to load")
    parser.add_argument("--cmd", action="store_true", help="the shell is cmd")
    parser.add_argument("shell", nargs="*")
    args = parser.parse_args()
    if args.recipe:
        args.recipe.parent.mkdir(parents=True, exist_ok=True)
        args.recipe.write_text(RECIPE, encoding="utf-8")
        return 0
    term = Terminal(args.shell)
    try:
        walk(term, args.load, args.wait, args.cmd)
    except AssertionError as exc:
        print(f"FAILED: {exc}\n--- the terminal\n{term.text()[-3000:]}\n--- as received\n{term.seen[-1500:]!r}")
        return 1
    finally:
        term.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
