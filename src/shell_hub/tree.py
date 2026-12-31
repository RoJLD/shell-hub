"""The folders as a tree, with what git sees as changed: what is shown, what a key does, and the lines to draw.

Nothing here touches the terminal: pane.py reads the keys and draws. Only names are read, never a file's content.
"""

from __future__ import annotations

import os
import subprocess
import unicodedata
from dataclasses import dataclass, field

from .messages import t

CONFLICT, NEW, GONE = "!", "?", "D"
STYLES = {CONFLICT: "1;31", NEW: "32", "A": "32", GONE: "31", "inside": "33", "here": "1", "dim": "2"}
HELP = ("↑↓ ←→ move · Enter to the line", "m changed only · q close")


def repo_of(folder: str) -> str | None:
    """The top folder of the git repo this folder is in. The path is kept as it is written: no link is followed."""
    here = os.path.abspath(folder)
    while True:
        if os.path.exists(os.path.join(here, ".git")):
            return here
        above = os.path.dirname(here)
        if above == here:
            return None
        here = above


def inside(path: str, folder: str) -> bool:
    path, folder = os.path.normcase(path), os.path.normcase(folder)
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


@dataclass
class Changes:
    marks: dict[str, str] = field(default_factory=dict)  # path -> one letter
    holding: set[str] = field(default_factory=set)  # the folders with a change somewhere below


def _mark(state: str) -> str:
    if "U" in state or state in ("AA", "DD"):
        return CONFLICT
    if state == "??":
        return NEW
    return state[1] if state[1] != " " else state[0]


def parse_status(output: str, top: str) -> dict[str, str]:
    """`git status --porcelain -z --no-renames`: two letters, a space, a path; a new folder ends with a slash."""
    return {os.path.join(top, *entry[3:].rstrip("/").split("/")): _mark(entry[:2])
            for entry in output.split("\0") if len(entry) > 3}


def read_changes(repos: list[str]) -> Changes:
    found = Changes()
    for top in repos:
        try:
            # No optional lock: this runs every few seconds, beside the git commands the person types.
            done = subprocess.run(
                ["git", "--no-optional-locks", "-C", top, "status", "--porcelain", "-z", "--no-renames"],
                stdin=subprocess.DEVNULL, capture_output=True, timeout=60,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.TimeoutExpired):
            continue
        if done.returncode != 0:
            continue
        for path, mark in parse_status(os.fsdecode(done.stdout), top).items():
            found.marks[path] = mark
            above = os.path.dirname(path)
            while above not in found.holding and inside(above, top):
                found.holding.add(above)
                above = os.path.dirname(above)
    return found


@dataclass
class Row:
    path: str
    name: str
    depth: int
    folder: bool
    open: bool = False
    mark: str = ""
    holds: bool = False  # a change somewhere below


class Tree:
    def __init__(self, folder: str) -> None:
        self.root = self.here = self.selected = ""
        self.opened: set[str] = set()
        self.shut: set[str] = set()  # closed by hand among those that "changed only" opens by itself
        self.changes = Changes()
        self.changed_only = False
        self.rows: list[Row] = []
        self.first = 0
        self.show(folder)

    def show(self, folder: str) -> None:
        """Follow the shell to this folder. In a repo the tree starts at its top, elsewhere it moves only if it must."""
        folder = os.path.abspath(folder)
        repo = repo_of(folder)
        if repo or not self.root or not inside(folder, self.root):
            self.root = repo or folder
        self.here = self.selected = folder
        while inside(folder, self.root):
            self.opened.add(folder)
            self.shut.discard(folder)
            if os.path.dirname(folder) == folder:
                break
            folder = os.path.dirname(folder)
        self.refresh()

    def take(self, changes: Changes) -> None:
        self.changes = changes
        self.refresh()

    def repos(self) -> list[str]:
        """The repos to ask for changes: the one of the root, and those opened below it."""
        found = [repo_of(self.root)]
        found += [row.path for row in self.rows if row.open and os.path.exists(os.path.join(row.path, ".git"))]
        return list(dict.fromkeys(top for top in found if top))

    def refresh(self) -> None:
        self.rows = [self._row(self.root, os.path.basename(self.root) or self.root, 0, True, "")]
        if self.rows[0].open:
            self._below(self.rows[0])
        paths = [row.path for row in self.rows]
        while self.selected not in paths:  # gone, or in a folder now closed: the nearest one above it
            above = os.path.dirname(self.selected)
            self.selected = self.root if above == self.selected else above

    def _row(self, path: str, name: str, depth: int, folder: bool, above: str) -> Row:
        mark = self.changes.marks.get(path) or (NEW if above == NEW else "")
        holds = path in self.changes.holding
        is_open = folder and (path in self.opened or self.changed_only and holds) and path not in self.shut
        return Row(path, name, depth, folder, is_open, mark, holds)

    def _below(self, row: Row) -> None:
        names: dict[str, bool] = {}
        try:
            with os.scandir(row.path) as entries:
                for entry in entries:
                    try:
                        names[entry.name] = entry.is_dir()
                    except OSError:
                        names[entry.name] = False
        except OSError:
            pass  # not ours to read, or gone: shown empty
        names.pop(".git", None)
        if row.holds:  # what was deleted is no longer in the folder: only git knows of it
            for path in self.changes.marks:
                if os.path.dirname(path) == row.path:
                    names.setdefault(os.path.basename(path), False)
            for path in self.changes.holding:
                if os.path.dirname(path) == row.path and path != row.path:
                    names.setdefault(os.path.basename(path), True)
        for name in sorted(names, key=lambda n: (not names[n], n.casefold(), n)):
            child = self._row(os.path.join(row.path, name), name, row.depth + 1, names[name], row.mark)
            if self.changed_only and not child.mark and not child.holds:
                continue
            self.rows.append(child)
            if child.open:
                self._below(child)

    def index(self) -> int:
        return next((i for i, row in enumerate(self.rows) if row.path == self.selected), 0)

    def current(self) -> Row:
        return self.rows[self.index()]

    def _open(self, path: str) -> None:
        self.opened.add(path)
        self.shut.discard(path)

    def key(self, name: str, page: int = 10) -> str | None:
        """Take one key. Returns "choose" or "close" when the caller has something to do, else None."""
        at, row = self.index(), self.current()
        steps = {"up": -1, "down": 1, "page-up": -page, "page-down": page, "home": -at, "end": len(self.rows)}
        if name in ("q", "escape", "ctrl-c", "ctrl-t"):
            return "close"
        if name == "enter":
            return "choose"
        if name in steps:
            self.selected = self.rows[min(max(0, at + steps[name]), len(self.rows) - 1)].path
        elif name == "right" and row.folder:
            if not row.open:
                self._open(row.path)
            elif at + 1 < len(self.rows) and self.rows[at + 1].depth > row.depth:
                self.selected = self.rows[at + 1].path
        elif name == "left":
            if at == 0:  # above the top of the tree: start it one folder higher
                self._open(self.root)
                self.root = os.path.dirname(self.root)
                self._open(self.root)
                self.selected = self.root
            elif row.open:
                self.opened.discard(row.path)
                self.shut.add(row.path)
            else:
                self.selected = os.path.dirname(row.path)
        elif name == "m":
            self.changed_only = not self.changed_only
        self.refresh()
        return None


# --- the lines to draw ------------------------------------------------------------------------------------------


def _cells(char: str) -> int:
    return 0 if unicodedata.combining(char) else 2 if unicodedata.east_asian_width(char) in "WF" else 1


def cut(text: str, width: int) -> str:
    """What fits in this width. A name can hold anything: what a terminal would obey is shown as �."""
    text = "".join(c if c.isprintable() else "�" for c in text)
    if sum(map(_cells, text)) <= width:
        return text
    kept, used = "", 1
    for char in text:
        used += _cells(char)
        if used > width:
            break
        kept += char
    return kept + "…"


def _paint(text: str, *styles: str) -> str:
    codes = ";".join(STYLES.get(style, "33") for style in styles)  # 33, yellow: modified, and the other letters
    return f"\x1b[{codes}m{text}\x1b[0m" if codes else text


def _line(tree: Tree, row: Row, width: int) -> str:
    sign = ("▾ " if row.open else "▸ ") if row.folder else "  "
    note = row.mark or ("•" if row.holds else "")
    here = " ◂" if row.path == tree.here else ""
    end = here + (f" {note}" if note else "")
    text = cut("  " * row.depth + sign + row.name, max(1, width - len(end)))
    if row.path == tree.selected:
        return f"\x1b[7m{text}{end}\x1b[0m"
    style = [row.mark] if row.mark else ["inside"] if row.holds else []
    return _paint(text + end, *(["here"] if here else []), *style)


def frame(tree: Tree, width: int, height: int, message: str = "") -> list[str]:
    """As many lines as the pane has: the tree, then a count, then what the keys do or what was just done."""
    width = max(8, width - 1)
    room = max(1, height - 3)
    at = tree.index()
    tree.first = min(max(tree.first, at - room + 1), at, max(0, len(tree.rows) - room))
    lines = [_line(tree, row, width) for row in tree.rows[tree.first: tree.first + room]]
    lines += [""] * (room - len(lines))
    count = len(tree.changes.marks)
    said = t("{count} changed", count=count) if count else t("nothing changed") if tree.repos() else t("not a git repo")
    lines.append(_paint(cut(said + (" · " + t("changed only") if tree.changed_only else ""), width), "inside"))
    below = message.split("\n") if message else [t(HELP[0]), t(HELP[1])]
    lines += [_paint(cut(line, width), *([] if message else ["dim"])) for line in (*below, "")[:2]]
    return lines[-height:] if height < len(lines) else lines
