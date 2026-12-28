"""What several commands share: the shell in use, the terminal, small lookups."""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

from ..messages import t
from ..store import (
    FALLBACK,
    Recipe,
    StoreError,
    load,
    store_dir,
)

SHELLS = sorted(FALLBACK)


def detect_shell() -> str:
    """The shell to write for when --shell is not given."""
    forced = os.environ.get("HUB_SHELL")
    if forced:
        if forced not in FALLBACK:
            raise StoreError(t("HUB_SHELL is {shell}: use one of {shells}", shell=forced, shells=", ".join(SHELLS)))
        return forced
    if os.environ.get("MSYSTEM"):  # Git Bash, MSYS2
        return "bash"
    if os.name == "nt":
        return "pwsh"
    name = Path(os.environ.get("SHELL") or "bash").name
    return name if name in FALLBACK else "bash"


def one_line(command: str) -> str:
    return " ⏎ ".join(command.splitlines())


def load_checked() -> list[Recipe]:
    recipes = load()
    if not recipes:
        raise StoreError(t("no recipe in {folder}: run `hub init` first", folder=store_dir()))
    return recipes


def find(recipes: list[Recipe], recipe_id: str) -> Recipe:
    for r in recipes:
        if r.id == recipe_id:
            return r
    raise StoreError(t("no recipe with id {name}", name=recipe_id))


def values(pairs: list[str]) -> dict[str, str]:
    out = {}
    for pair in pairs or []:
        name, sep, value = pair.partition("=")
        if not sep:
            raise StoreError(t("-p expects name=value, got {pair}", pair=pair))
        out[name] = value
    return out


def _msys_terminal(fd: int) -> bool:
    """Is this the terminal of Git Bash's own window (mintty)? It reaches a Windows program as a pipe with this name.

    Windows gives such a program a hidden console as well: reading from that one waits for keys nobody can type.
    """
    if sys.platform != "win32":
        return False
    import ctypes
    import msvcrt

    held = ctypes.create_string_buffer(4 + 2 * 1024)  # FILE_NAME_INFO: the length in bytes, then the name
    try:
        handle = ctypes.c_void_p(msvcrt.get_osfhandle(fd))
    except OSError:
        return False
    if not ctypes.windll.kernel32.GetFileInformationByHandleEx(handle, 2, held, len(held)):
        return False
    name = held.raw[4:4 + int.from_bytes(held.raw[:4], "little")].decode("utf-16-le", "replace")
    return bool(re.search(r"(msys|cygwin)-[0-9a-f]+-pty\d+-(from|to)-master", name))


def in_git_bash_window() -> bool:
    """Git Bash in its own window, where no Windows program can read single keys (fzf waits for ever there)."""
    return _msys_terminal(0) and _msys_terminal(2)


class Tty:
    """The terminal itself, so that stdout stays free for the chosen command."""

    def __init__(self) -> None:
        self.inp, self.out, self._opened = sys.stdin, sys.stderr, []
        if os.environ.get("HUB_NO_TTY"):
            return
        if in_git_bash_window():
            self.inp = open(0, "r", encoding="utf-8", errors="replace", closefd=False)
            self.out = open(2, "w", encoding="utf-8", errors="replace", closefd=False)
            self._opened = [self.inp, self.out]
            return
        names = ("CONIN$", "CONOUT$") if os.name == "nt" else ("/dev/tty", "/dev/tty")
        try:
            inp = open(names[0], "r", encoding="utf-8", errors="replace")
            out = open(names[1], "w", encoding="utf-8", errors="replace")
        except OSError:
            return
        self.inp, self.out, self._opened = inp, out, [inp, out]

    def say(self, text: str = "") -> None:
        print(text, file=self.out, flush=True)

    def ask(self, prompt: str) -> str | None:
        print(prompt, end="", file=self.out, flush=True)
        line = self.inp.readline()
        return None if line == "" else line.strip()

    def close(self) -> None:
        for handle in self._opened:
            handle.close()
