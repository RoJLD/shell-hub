"""hub rm: take a recipe out."""

from __future__ import annotations

import argparse

from .. import favourites
from ..messages import t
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
            raise StoreError(t("{id} is not a recipe you set aside", id=args.id))
        write_marks(verified, [i for i in hidden if i != args.id])
        print(t("{id}: back", id=args.id))
        return 0
    recipe = lookup(load(), args.id)
    if recipe.writable:
        path = take_out(recipe)
        print(t("removed {id} from {path}", id=recipe.id, path=path))
        if recipe.favourite and not recipe.hides:
            favourites.unpin(recipe)
        if recipe.hides:
            print(t("the one from {store} is back in its place: run `hub rm {id}` again to hide it",
                    store=recipe.hides[0], id=recipe.id))
        return 0
    write_marks(verified, [*hidden, recipe.id])
    print(t("{id} comes from {store}: no longer shown; `hub rm --undo {id}` brings it back", id=recipe.id,
            store=recipe.store))
    return 0


def register(sub) -> None:
    p = sub.add_parser("rm", help="remove a recipe of yours, or hide one from the seeds or a team")
    p.add_argument("id")
    p.add_argument("--undo", action="store_true", help="show again a hidden recipe")
    p.set_defaults(run=cmd_rm)
