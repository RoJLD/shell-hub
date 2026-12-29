"""The built-in picker: a list that narrows while you type, moved with the arrows.

Three layers, so that most of it is tested without a terminal:
- `Picker` holds what is typed and what is selected, and answers to keys by name;
- `frame` turns that into the lines to draw;
- `run` reads real keys and draws, on a POSIX terminal or a Windows console.

`run` raises `Unavailable` when this terminal cannot do it; the caller then falls back to the numbered list.
"""

from __future__ import annotations

import os
import shutil
import sys
from collections.abc import Callable
from dataclasses import dataclass, field

from .messages import t
from .search import rank
from .store import PROJECT, Recipe

ROWS = 10
HELP = "↑↓ move · Enter choose · Ctrl+Y copy · Tab details · Esc cancel"


class Unavailable(Exception):
    """This terminal cannot run the built-in picker."""


@dataclass
class Picker:
    recipes: list[Recipe]
    shell: str
    usage: dict[str, int] = field(default_factory=dict)
    query: str = ""
    selected: int = 0
    details: bool = False
    context: str = ""  # one line under the search: the lot in progress
    copy: bool = False  # chosen with Ctrl+Y: the command goes to the clipboard, not on the line
    matches: list[Recipe] = field(default_factory=list)

    def __post_init__(self) -> None:
        self._search()

    def _search(self) -> None:
        self.matches = rank(self.query, self.recipes, self.shell, self.usage)
        self.selected = min(self.selected, max(0, len(self.matches) - 1))

    def current(self) -> Recipe | None:
        return self.matches[self.selected] if self.matches else None

    def key(self, name: str) -> str | None:
        """Take one key. Returns "choose" or "cancel" when the picker is over, else None."""
        if name in ("enter", "ctrl-y"):
            self.copy = name == "ctrl-y" and bool(self.matches)
            return "choose" if self.matches else None
        if name in ("escape", "ctrl-c", "ctrl-g"):
            return "cancel"
        if name == "up":
            self.selected = max(0, self.selected - 1)
        elif name == "down":
            self.selected = min(max(0, len(self.matches) - 1), self.selected + 1)
        elif name == "tab":
            self.details = not self.details
        elif name == "backspace":
            self.query, self.selected = self.query[:-1], 0
            self._search()
        elif name == "ctrl-u":
            self.query, self.selected = "", 0
            self._search()
        elif len(name) == 1 and name.isprintable():
            self.query, self.selected = self.query + name, 0
            self._search()
        return None


def marks(recipe: Recipe, shell: str) -> str:
    """Two characters: ✓ when checked in this shell, ! when the command deletes or overwrites."""
    return ("✓" if recipe.is_verified(shell) else " ") + ("!" if recipe.danger else " ")


def origin(recipe: Recipe) -> str:
    """The project a recipe belongs to, shown because someone else may have written it."""
    return f"  @{recipe.store.removeprefix(PROJECT)}" if recipe.of_project else ""


def label(recipe: Recipe, shell: str) -> str:
    tags = "  " + " ".join(f"#{tag}" for tag in recipe.tags) if recipe.tags else ""
    return f"{marks(recipe, shell)} {recipe.intent}  [{recipe.id}]{origin(recipe)}{tags}"


def _cut(text: str, width: int) -> str:
    text = " ⏎ ".join(text.splitlines())
    return text if len(text) <= width else text[: max(0, width - 1)] + "…"


def frame(picker: Picker, width: int = 100, rows: int = ROWS) -> list[str]:
    """The lines to draw, always the same number of them so that a redraw covers the last one."""
    width = max(20, width - 1)
    total = len(picker.matches)
    lines = [_cut(f"hub> {picker.query}▏  "
                  + t("{shown} of {total}", shown=total, total=len(picker.recipes)) + f" · {t(HELP)}", width)]
    if picker.context:
        lines.append(_cut(f"  {picker.context}", width))
    first = max(0, picker.selected - rows + 1)  # past the last row, the list follows the selection
    shown = picker.matches[first: first + rows]
    for offset, recipe in enumerate(shown):
        pointer = ">" if first + offset == picker.selected else " "
        lines.append(_cut(f"{pointer} {label(recipe, picker.shell)}", width))
    lines += [""] * (rows - len(shown))
    current = picker.current()
    if current is None:
        lines += [_cut(t("  nothing matches: erase a word, or Esc"), width), "", ""]
    else:
        found = current.variant_for(picker.shell)
        lines.append(_cut(f"  {found[1] if found else ''}", width))
        if picker.details:
            checked = ", ".join(current.verified) or t("nowhere yet")
            lines.append(_cut(t("  checked in: {shells}", shells=checked)
                              + ("  · " + t("deletes or overwrites") if current.danger else ""), width))
            lines.append(_cut(f"  {current.notes}" if current.notes else "", width))
        else:
            lines += ["", ""]
    return lines


# --- keys -------------------------------------------------------------------------------------------------------

_CONTROL = {"\r": "enter", "\n": "enter", "\x1b": "escape", "\x03": "ctrl-c", "\x07": "ctrl-g", "\t": "tab",
            "\x7f": "backspace", "\x08": "backspace", "\x15": "ctrl-u", "\x19": "ctrl-y", "\x10": "up", "\x0e": "down"}
_CSI = {"A": "up", "B": "down"}
_WINDOWS = {"H": "up", "P": "down"}


def decode_posix(read: Callable[[], str], pending: Callable[[], bool]) -> str:
    """One key from a POSIX terminal. `read` gives one character, `pending` says whether more wait."""
    char = read()
    if char == "\x1b" and pending():
        follow = read()
        if follow in "[O":
            code = read()
            while code.isdigit() or code == ";":  # sequences with numbers: read to their last letter
                code = read()
            return _CSI.get(code, "ignored")
        return "ignored"
    return _CONTROL.get(char, char if char.isprintable() else "ignored")


def decode_windows(read: Callable[[], str]) -> str:
    """One key from a Windows console (`msvcrt.getwch`)."""
    char = read()
    if char in ("\x00", "\xe0"):
        return _WINDOWS.get(read(), "ignored")
    return _CONTROL.get(char, char if char.isprintable() else "ignored")


# --- terminal ---------------------------------------------------------------------------------------------------

def _posix_session():
    if sys.platform == "win32":
        raise Unavailable(t("not a POSIX terminal"))
    import codecs
    import select
    import termios
    import tty

    try:
        fd = os.open("/dev/tty", os.O_RDWR | os.O_NOCTTY)
    except OSError as exc:
        raise Unavailable(str(exc)) from exc
    try:
        saved = termios.tcgetattr(fd)
        tty.setcbreak(fd)
    except (termios.error, OSError) as exc:
        os.close(fd)
        raise Unavailable(str(exc)) from exc
    decoder = codecs.getincrementaldecoder("utf-8")("replace")

    def read() -> str:
        while True:
            data = os.read(fd, 1)
            if not data:
                return "\x1b"  # the terminal went away: cancel
            char = decoder.decode(data)
            if char:
                return char

    def pending() -> bool:
        return bool(select.select([fd], [], [], 0.05)[0])

    def write(text: str) -> None:
        os.write(fd, text.encode("utf-8", "replace"))

    def close() -> None:
        termios.tcsetattr(fd, termios.TCSADRAIN, saved)
        os.close(fd)

    return (lambda: decode_posix(read, pending)), write, close, fd


def _windows_session():
    if sys.platform != "win32":
        raise Unavailable(t("not a Windows console"))
    if os.environ.get("MSYSTEM"):
        raise Unavailable(t("Git Bash's terminal is not a Windows console"))
    try:
        import ctypes
        import msvcrt

        out = open("CONOUT$", "w", encoding="utf-8", errors="replace")  # noqa: SIM115
        handle = msvcrt.get_osfhandle(out.fileno())
        kernel = ctypes.windll.kernel32
        mode = ctypes.c_uint32()
        if not kernel.GetConsoleMode(handle, ctypes.byref(mode)):
            raise OSError(t("no console"))
        if not kernel.SetConsoleMode(handle, mode.value | 0x0004):  # escape sequences understood
            raise OSError(t("this console does not take escape sequences"))
    except (ImportError, OSError, AttributeError) as exc:
        raise Unavailable(str(exc)) from exc

    def write(text: str) -> None:
        out.write(text)
        out.flush()

    def close() -> None:
        kernel.SetConsoleMode(handle, mode.value)
        out.close()

    return (lambda: decode_windows(msvcrt.getwch)), write, close, out.fileno()


def run(picker: Picker) -> Recipe | None:
    """Draw the picker on the terminal and return the chosen recipe, or None when cancelled."""
    if os.environ.get("HUB_NO_TTY"):
        raise Unavailable(t("HUB_NO_TTY is set"))
    next_key, write, close, fd = _windows_session() if sys.platform == "win32" else _posix_session()
    height = 0
    try:
        write("\n\x1b[?25l")  # leave the prompt line; hide the cursor while drawing
        while True:
            try:
                width = os.get_terminal_size(fd).columns
            except OSError:
                width = shutil.get_terminal_size().columns
            lines = frame(picker, width)
            if height:
                write(f"\x1b[{height}A")
            write("".join(f"\r\x1b[2K{line}\n" for line in lines))
            height = len(lines)
            outcome = picker.key(next_key())
            if outcome:
                return picker.current() if outcome == "choose" else None
    except KeyboardInterrupt:
        return None
    finally:
        if height:
            write(f"\x1b[{height}A")
        write("\r\x1b[J\x1b[?25h")  # erase the picker, show the cursor again
        close()


if __name__ == "__main__":  # pragma: no cover
    sys.exit("run `hub pick`")
