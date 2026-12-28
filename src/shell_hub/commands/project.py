"""hub project: the recipes the current git repo keeps for itself."""

from __future__ import annotations

import argparse
from pathlib import Path

from .. import project, usage
from ..messages import t
from ..store import Recipe, StoreError, load
from ._common import one_line


def _plain(text: str) -> str:
    """The text without what could hide or move something on the terminal: a stranger may have written it."""
    return "".join(c if c.isprintable() else "?" for c in one_line(text))


def _list(recipes: list[Recipe]) -> None:
    for r in recipes:
        print(f"{_plain(r.id):<24} {_plain(r.intent)}" + ("  " + t("(danger: deletes or overwrites)") if r.danger else ""))
        for key, command in r.variants.items():
            print(f"    [{_plain(key)}] {_plain(command)}")


def _status(top: Path, folder: Path | None) -> None:
    here = project.name(top)
    print(t("project   {name} ({folder})", name=here, folder=top))
    if folder is None or not folder.is_dir():
        print(t("recipes   none of its own: hub add <id> \"<intent>\" ... --project"))
    else:
        answer = project.answer(top)
        state = t("read") if answer else t("not read: hub project trust") if answer is None else t("ignored")
        print(t("recipes   {count} in {folder}, {state}", count=len(load(folder)), folder=folder, state=state))
    picked = usage.picked_in(here)
    print(t("picked    {count} times here", count=sum(picked.values())))
    for recipe_id, n in picked.most_common(10):
        print(f"{n:>5}  {recipe_id}")


def cmd_project(args: argparse.Namespace) -> int:
    top = project.root()
    if top is None:
        raise StoreError(t("not in a git repo: a project is the repo of the current folder"))
    folder = project.folder(top)
    if args.action is None:
        _status(top, folder)
        return 0
    if folder is None or not folder.is_dir():
        raise StoreError(t("this project has no recipes of its own"))
    if args.action == "ignore":
        project.remember(top, False)
        print(t("{folder}: ignored; `hub project trust` changes that", folder=folder))
        return 0
    recipes = load(folder)  # a file that cannot be read stops here, before anything is accepted
    _list(recipes)
    project.remember(top, True)
    print(t("{count} recipes of {folder} are now read when you are in this project; `hub project ignore` stops that",
            count=len(recipes), folder=folder))
    return 0


def register(sub) -> None:
    p = sub.add_parser("project", help="the recipes kept in the current git repo, and what you pick there")
    p.add_argument("action", nargs="?", choices=["trust", "ignore"],
                   help="trust: show the recipes of this repo and read them from now on; ignore: leave them out")
    p.set_defaults(run=cmd_project)
