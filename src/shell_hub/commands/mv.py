"""hub mv: rename a recipe, or move it to another file of the store."""

from __future__ import annotations

import argparse

from ..messages import t
from ..store import (
    StoreError,
    load,
    lookup,
    move,
    new_problems,
    put,
    read_marks,
    store_dir,
    write_marks,
)


def rename(old_id: str, new_id: str) -> None:
    """Make the personal recipes that pointed to the old id point to the new one."""
    for r in load(store_dir()):
        if old_id in r.see_also:
            r.see_also = [new_id if other == old_id else other for other in r.see_also]
            put(r)


def cmd_mv(args: argparse.Namespace) -> int:
    if not args.new_id and not args.file:
        raise StoreError(t("give a new id, or --file to move the recipe to another file"))
    recipes = load()
    recipe = lookup(recipes, args.id)
    old_id, new_id = recipe.id, args.new_id or recipe.id
    if new_id != old_id:
        recipe.id = new_id
        recipe.aliases = [a for a in recipe.aliases if a != new_id]
        found = new_problems(load(), recipes)
        if found:
            raise StoreError("; ".join(found))
    if recipe.store == "personal":
        path = move(recipe, args.file, old_id) if args.file else put(recipe, old_id=old_id)
    else:
        path = put(recipe, args.file or "local")
        if new_id != old_id:
            verified, hidden = read_marks()
            write_marks(verified, [*hidden, old_id])
            print(t("{old_id} comes from {store}: {new_id} is your copy of it, and {old_id} is hidden", old_id=old_id,
                    store=recipe.store, new_id=new_id))
    if new_id != old_id:
        rename(old_id, new_id)
    print(t("{new_id} is in {path}", new_id=new_id, path=path))
    return 0


def register(sub) -> None:
    p = sub.add_parser("mv", help="rename a recipe, or move it to another file of your store")
    p.add_argument("id")
    p.add_argument("new_id", nargs="?")
    p.add_argument("--file", help="file of the store to move it to")
    p.set_defaults(run=cmd_mv)
