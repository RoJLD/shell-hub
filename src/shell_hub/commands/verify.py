"""hub verify: record that a recipe works in a shell."""

from __future__ import annotations

import argparse

from ..messages import t
from ..store import (
    StoreError,
    lookup,
    put,
    read_marks,
    write_marks,
)
from ._common import SHELLS, detect_shell, load_checked


def cmd_verify(args: argparse.Namespace) -> int:
    shell = args.shell or detect_shell()
    recipe = lookup(load_checked(), args.id)
    mark = recipe.mark_for(shell)
    if mark is None:
        raise StoreError(t("{id} has no spelling for {shell}", id=recipe.id, shell=shell))
    if recipe.store == "personal":
        recipe.verified = [v for v in recipe.verified if v != mark] + ([] if args.undo else [mark])
        put(recipe)
    else:  # a mark beside the recipe, not a copy of it: an upgrade still reaches it
        verified, hidden = read_marks()
        verified.setdefault(recipe.mark_key, {})[mark] = False if args.undo else recipe.variant_for(shell)[1]
        write_marks(verified, hidden)
    print(t("{id}: no longer verified in {mark}", id=recipe.id, mark=mark) if args.undo
          else t("{id}: verified in {mark}", id=recipe.id, mark=mark))
    return 0


def register(sub) -> None:
    p = sub.add_parser("verify", help="record that a recipe works in a shell")
    p.add_argument("id")
    p.add_argument("--shell", choices=SHELLS)
    p.add_argument("--undo", action="store_true")
    p.set_defaults(run=cmd_verify)
