"""What Ctrl+G shows above the recipes: commands that come from elsewhere, in groups with a title.

A provider is a module of this package named in PROVIDERS, with `groups(shell, recipes) -> list[Group]`. It
reads local files only: the picker waits for it. A new source is a new module and one line here.
"""

from __future__ import annotations

import importlib
import os
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from .errors import StoreError
from .messages import t
from .store import Recipe

PROVIDERS = (  # in the order they are shown
    "shift_group",
    "focus_group",
    "waiting",
    "favourites",
)


@dataclass
class Entry(Recipe):
    """A command to place on the line that is no recipe: it is not counted, not verified, and its values are not kept.

    A parameter with `word: True` is a text: its value is written as one word that the shell reads as it is.
    """

    who: str = ""  # who asks for it: an agent, a project
    reason: str = ""  # why, on one line
    note: str = ""  # what to know before running it, said again once it is chosen
    folder: str = ""  # where it runs; "" is anywhere
    literal: bool = False  # {{name}} in the command is part of it, not a parameter
    # Asked once the entry is chosen, in place of its parameters: ask(tty, shell) gives the command, or None for none.
    ask: Callable[[Any, str], str | None] | None = None
    on_pick: Callable[[], None] | None = None  # called once the command is on the line
    on_refuse: Callable[[], None] | None = None  # called by Ctrl+X, which takes the entry away

    def params_in(self, shell: str) -> list[str]:
        return [] if self.literal else super().params_in(shell)

    def render(self, shell: str, values: dict[str, str] | None = None) -> str:
        found = self.variant_for(shell)
        if self.literal and found:
            command = found[1]
        else:
            given = {name: str(spec["default"]) for name, spec in self.params.items() if "default" in spec}
            given.update(values or {})
            command = super().render(shell, {
                name: _word(value, shell) if (self.params.get(name) or {}).get("word") else value
                for name, value in given.items()})
        return _there(self.folder, shell) + command


def _word(text: str, shell: str) -> str:
    from .commands.history import _word as word

    return word(text, shell)


def _there(folder: str, shell: str) -> str:
    """What goes to the folder first, "" when the shell is in it. A command never runs where it was not meant to."""
    if not folder or os.path.normcase(os.path.realpath(folder)) == os.path.normcase(os.path.realpath(os.getcwd())):
        return ""
    if not os.path.isdir(folder):
        raise StoreError(t("the folder of this command is gone: {folder}", folder=folder))
    word = _word(folder, shell)
    if shell == "pwsh":  # Windows PowerShell has no &&
        return f"Set-Location -LiteralPath {word} -ErrorAction Stop; "
    if shell == "cmd":
        return f"cd /d {word} && "
    return f"cd {word}; " if shell == "nu" else f"cd {word} && "


@dataclass
class Group:
    title: str
    entries: list[Recipe] = field(default_factory=list)
    shown: int = 4  # how many before anything is typed
    word: str = ""  # what to type to see them all
    source: str = ""  # the provider it comes from, set by `read`
    selected: bool = False  # the selection starts here: only for commands the person chose to be led through

    def heading(self) -> str:
        total = len(self.entries)
        if total <= self.shown:
            return self.title
        cut = t("{shown} of {total}", shown=self.shown, total=total)
        return f"{self.title} ({cut}" + (t("; type « {word} » for all", word=self.word) if self.word else "") + ")"


def read(shell: str, recipes: list[Recipe]) -> tuple[list[Group], list[str]]:
    """The groups that have something to show here, and what could not be read: a source that fails must not take the
    recipes away. An entry two providers give is kept in the first one."""
    seen: set[str] = set()
    out, failed = [], []
    for name in PROVIDERS:
        try:
            found = importlib.import_module(f"{__package__}.{name}").groups(shell, recipes)
        except Exception as exc:
            failed.append(t("the part « {name} » of Ctrl+G could not be read: {exc}", name=name, exc=repr(exc)))
            continue
        for group in found:
            group.entries = [e for e in group.entries if e.id not in seen and e.variant_for(shell)]
            seen.update(e.id for e in group.entries)
            group.source = name
            if group.entries:
                out.append(group)
    return out, failed


def replaced(shown: list[Group], source: str, found: list[Group]) -> list[Group]:
    """These groups with those of one provider changed, each still at the place of its provider."""
    for group in found:
        group.source = source
    place = {name: i for i, name in enumerate(PROVIDERS)}
    return sorted([*(g for g in shown if g.source != source), *found], key=lambda g: place.get(g.source, -1))
