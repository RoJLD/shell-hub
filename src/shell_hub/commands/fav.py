"""hub fav: pin recipes at the top of the picker."""

from __future__ import annotations

import argparse
import sys

from .. import favourites
from ..messages import t
from ..store import lookup
from ._common import load_checked


def cmd_fav(args: argparse.Namespace) -> int:
    recipes = load_checked()
    if not args.ids:
        found = favourites.ordered(recipes)
        for r in found:
            print(f"★ {r.id:<24} {r.intent}")
        if not found:
            print(t("no favourite yet: hub fav <id> pins a recipe at the top of the picker"), file=sys.stderr)
        return 0 if found else 1
    for recipe in [lookup(recipes, name) for name in args.ids]:  # all of them exist, or nothing changes
        if args.remove:
            favourites.unpin(recipe)
            print(t("{id}: no longer a favourite", id=recipe.id))
        else:
            favourites.pin(recipe)
            print(t("★ {id}: at the top of the picker", id=recipe.id))
    return 0


def register(sub) -> None:
    p = sub.add_parser("fav", help="pin recipes and scripts at the top of the picker; alone, list your favourites")
    p.add_argument("ids", nargs="*", metavar="id")
    p.add_argument("--remove", action="store_true", help="no longer a favourite")
    p.set_defaults(run=cmd_fav)
