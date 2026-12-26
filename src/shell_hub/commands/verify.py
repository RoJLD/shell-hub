"""hub verify: record that a recipe works in a shell."""

from __future__ import annotations

import argparse

from ..store import (
    StoreError,
    load_file,
    save_file,
)
from ._common import SHELLS, detect_shell, find, load_checked


def cmd_verify(args: argparse.Namespace) -> int:
    shell = args.shell or detect_shell()
    recipe = find(load_checked(), args.id)
    if recipe.variant_for(shell) is None:
        raise StoreError(f"{recipe.id} has no spelling for {shell}")
    in_file = load_file(recipe.source)
    for r in in_file:
        if r.id == recipe.id:
            if args.undo:
                r.verified = [s for s in r.verified if s != shell]
            elif shell not in r.verified:
                r.verified.append(shell)
    save_file(recipe.source, in_file)
    print(f"{recipe.id}: {'no longer ' if args.undo else ''}verified in {shell}")
    return 0


def register(sub) -> None:
    p = sub.add_parser("verify", help="record that a recipe works in a shell")
    p.add_argument("id")
    p.add_argument("--shell", choices=SHELLS)
    p.add_argument("--undo", action="store_true")
    p.set_defaults(run=cmd_verify)
