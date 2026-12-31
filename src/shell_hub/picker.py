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

from . import favourites
from .groups import Entry, Group, replaced
from .messages import t
from .search import rank
from .store import PROJECT, Recipe

ROWS = 10
HELP = "↑↓ move · Enter choose · Ctrl+F favourite · Ctrl+Y copy · Tab details · Esc cancel"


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
    groups: list[Group] = field(default_factory=list)  # shown above the recipes
    matches: list[Recipe] = field(default_factory=list)
    headings: dict[int, str] = field(default_factory=dict)  # drawn above the match of this number

    def __post_init__(self) -> None:
        self._search(first=True)

    def _search(self, first: bool = False) -> None:
        """What matches now. `first` puts the selection back at the start of the list."""
        recipes = rank(self.query, self.recipes, self.shell, self.usage)
        self.matches, self.headings = [], {}
        if self.query.strip():  # what is searched by its name is a recipe first
            self._part(t("RECIPES") if any(isinstance(e, Entry) for g in self.groups for e in g.entries) else "", recipes)
            for group in self.groups:  # those that are recipes are found above
                entries: list[Recipe] = [e for e in group.entries if isinstance(e, Entry)]
                order = {e.id: -number for number, e in enumerate(entries)}  # ties keep the order of the group
                self._part(group.title, rank(self.query, entries, self.shell, order))
        else:
            for group in self.groups:
                self._part(group.heading(), group.entries[:group.shown])
            above = {r.id for r in self.matches}
            self._part(t("RECIPES") if self.matches else "", [r for r in recipes if r.id not in above])
        if first:
            # On a recipe, not on a command somebody else wrote: Enter pressed by habit must not take that one.
            led = {id(g.entries[0]) for g in self.groups if g.selected and g.entries}
            self.selected = next((i for i, r in enumerate(self.matches) if id(r) in led and not self.query.strip()),
                                 next((i for i, r in enumerate(self.matches) if not isinstance(r, Entry)), 0))
        self.selected = min(self.selected, max(0, len(self.matches) - 1))

    def _part(self, heading: str, found: list[Recipe]) -> None:
        if found and heading:
            self.headings[len(self.matches)] = heading
        self.matches += found

    @property
    def total(self) -> int:
        return len({r.id for r in [*self.recipes, *(e for g in self.groups for e in g.entries)]})

    @property
    def rows(self) -> int:
        """The lines of the list: as many recipes with groups above as without."""
        above = sum(1 + min(g.shown, len(g.entries)) for g in self.groups)
        return ROWS + (above + 1 if above else 0)

    def regroup(self, groups: list[Group]) -> None:
        """Other groups, while the picker is open. The selection stays on what it was on."""
        current = self.current()
        self.groups = [g for g in groups if g.entries]
        self._search()
        if current:
            self.selected = next((i for i, r in enumerate(self.matches) if r.id == current.id), self.selected)

    def _refuse(self) -> None:
        current = self.current()
        if isinstance(current, Entry) and current.on_refuse:
            current.on_refuse()
            for group in self.groups:
                group.entries = [e for e in group.entries if e is not current]
            self.regroup(self.groups)

    def _pin(self) -> None:
        """Pin the selected recipe, or no longer."""
        current = self.current()
        if current is None or isinstance(current, Entry):
            return
        (favourites.unpin if current.favourite else favourites.pin)(current)
        self.regroup(replaced(self.groups, "favourites", favourites.groups(self.shell, self.recipes)))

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
            self.query = self.query[:-1]
            self._search(first=True)
        elif name == "ctrl-u":
            self.query = ""
            self._search(first=True)
        elif name == "ctrl-f":
            self._pin()
        elif name == "ctrl-x":
            self._refuse()
        elif len(name) == 1 and name.isprintable():
            self.query += name
            self._search(first=True)
        return None


def marks(recipe: Recipe, shell: str) -> str:
    """Two characters: ✓ when checked in this shell, ! when the command deletes or overwrites."""
    return ("✓" if recipe.is_verified(shell) else " ") + ("!" if recipe.danger else " ")


def origin(recipe: Recipe) -> str:
    """The project a recipe belongs to, shown because someone else may have written it."""
    if isinstance(recipe, Entry):
        return "".join(f"  · {said}" for said in (recipe.who, recipe.reason) if said)
    return f"  @{recipe.store.removeprefix(PROJECT)}" if recipe.of_project else ""


def label(recipe: Recipe, shell: str) -> str:
    if isinstance(recipe, Entry):
        return f"{marks(recipe, shell)} {recipe.intent}{origin(recipe)}"
    tags = "  " + " ".join(f"#{tag}" for tag in recipe.tags) if recipe.tags else ""
    star = "★ " if recipe.favourite else ""
    count = len(recipe.steps_for(shell))
    steps = "  " + t("({count} steps)", count=count) if count else ""
    return f"{marks(recipe, shell)} {star}{recipe.intent}{steps}  [{recipe.id}]{origin(recipe)}{tags}"


def _cut(text: str, width: int) -> str:
    text = " ⏎ ".join(text.splitlines())
    return text if len(text) <= width else text[: max(0, width - 1)] + "…"


def frame(picker: Picker, width: int = 100, rows: int | None = None) -> list[str]:
    """The lines to draw, always the same number of them so that a redraw covers the last one."""
    width = max(20, width - 1)
    rows = picker.rows if rows is None else rows
    total = len(picker.matches)
    lines = [_cut(f"hub> {picker.query}▏  "
                  + t("{shown} of {total}", shown=total, total=picker.total) + f" · {t(HELP)}", width)]
    if picker.context:
        lines.append(_cut(f"  {picker.context}", width))
    drawn, at = [], 0  # the list with its headings, and the line of the selection
    for number, recipe in enumerate(picker.matches):
        if number in picker.headings:
            drawn.append(_cut(f"  {picker.headings[number]}", width))
        if number == picker.selected:
            at = len(drawn)
        pointer = ">" if number == picker.selected else " "
        drawn.append(_cut(f"{pointer} {label(recipe, picker.shell)}", width))
    first = max(0, at - rows + 1)  # past the last row, the list follows the selection
    shown = drawn[first: first + rows]
    lines += shown + [""] * (rows - len(shown))
    current = picker.current()
    if current is None:
        lines += [_cut(t("  nothing matches: erase a word, or Esc"), width), "", ""]
    else:
        lines.append(_cut(f"  {current.preview(picker.shell)}", width))
        if isinstance(current, Entry):
            lines.append(_cut("  " + " · ".join(filter(None, (
                current.who, current.reason, t("deletes or overwrites") if current.danger else "",
                t("Ctrl+X refuses it") if current.on_refuse else ""))), width))
            lines.append(_cut(f"  {current.note}" if current.note else "", width))
        elif picker.details:
            checked = ", ".join(current.verified) or t("nowhere yet")
            lines.append(_cut(t("  checked in: {shells}", shells=checked)
                              + ("  · " + t("deletes or overwrites") if current.danger else ""), width))
            lines.append(_cut(f"  {current.notes}" if current.notes else "", width))
        else:
            lines += ["", ""]
    return lines


# --- keys -------------------------------------------------------------------------------------------------------

_CONTROL = {"\r": "enter", "\n": "enter", "\x1b": "escape", "\x03": "ctrl-c", "\x07": "ctrl-g", "\t": "tab",
            "\x7f": "backspace", "\x08": "backspace", "\x15": "ctrl-u", "\x19": "ctrl-y", "\x18": "ctrl-x",
            "\x06": "ctrl-f", "\x10": "up", "\x0e": "down"}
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
    height, most = 0, picker.rows  # the same height until the end, even when a group empties
    try:
        write("\n\x1b[?25l")  # leave the prompt line; hide the cursor while drawing
        while True:
            try:
                size = os.get_terminal_size(fd)
            except OSError:
                size = shutil.get_terminal_size()
            # With groups the list is longer: never longer than the window, or it would be drawn over itself.
            room = max(ROWS, size.lines - 6) if size.lines else ROWS
            lines = frame(picker, size.columns, min(most, room))
            if height:
                write(f"\x1b[{height}A")
            write("".join(f"\r\x1b[2K{line}\n" for line in lines))
            if len(lines) < height:  # the window became smaller
                write("\x1b[J")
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
