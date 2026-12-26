"""hub rm: take a recipe out."""

from __future__ import annotations

import argparse

from ..store import (
    StoreError,
    load,
    lookup,
    read_marks,
    take_out,
    write_marks,
)


def cmd_rm(args: argparse.Namespace) -> int:
    verified, hidden = read_marks()
    if args.undo:
        if args.id not in hidden:
            raise StoreError(f"{args.id} is not a recipe you set aside")
        write_marks(verified, [i for i in hidden if i != args.id])
        print(f"{args.id}: back")
        return 0
    recipe = lookup(load(), args.id)
    if recipe.store == "personal":
        path = take_out(recipe.id)
        print(f"removed {recipe.id} from {path}")
        if recipe.hides:
            print(f"the one from {recipe.hides[0]} is back in its place: run `hub rm {recipe.id}` again to hide it")
        return 0
    write_marks(verified, [*hidden, recipe.id])
    print(f"{recipe.id} comes from {recipe.store}: no longer shown; `hub rm --undo {recipe.id}` brings it back")
    return 0


def register(sub) -> None:
    p = sub.add_parser("rm", help="remove a recipe of yours, or hide one from the seeds or a team")
    p.add_argument("id")
    p.add_argument("--undo", action="store_true", help="show again a hidden recipe")
    p.set_defaults(run=cmd_rm)
