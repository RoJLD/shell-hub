"""hub show: one recipe, every spelling."""

from __future__ import annotations

import argparse

from ..store import (
    FALLBACK,
)
from ._common import SHELLS, detect_shell, find, load_checked, values


def cmd_show(args: argparse.Namespace) -> int:
    recipe = find(load_checked(), args.id)
    if args.shell or args.param:
        shell = args.shell or detect_shell()
        print(recipe.render(shell, values(args.param)))
        return 0
    print(f"{recipe.id}: {recipe.intent}")
    if recipe.tags:
        print(f"tags: {', '.join(recipe.tags)}")
    for name, spec in recipe.params.items():
        print(f"param {name}: default {spec.get('default', '(none)')}" + (f", {spec['help']}" if spec.get("help") else ""))
    for shell, command in recipe.variants.items():
        runs = [s for s, chain in FALLBACK.items() if recipe.variant_for(s) == (shell, command)]
        checked = [s for s in runs if s in recipe.verified]
        state = f"verified in {', '.join(checked)}" if checked else "not verified"
        print(f"\n[{shell}] {state}")
        print(command)
    if recipe.danger:
        print("\ndanger: deletes or overwrites")
    if recipe.notes:
        print(f"\n{recipe.notes}")
    return 0


def register(sub) -> None:
    p = sub.add_parser("show", help="one recipe, every spelling; with --shell or -p, the command alone")
    p.add_argument("id")
    p.add_argument("--shell", choices=SHELLS)
    p.add_argument("-p", "--param", action="append", metavar="name=value")
    p.set_defaults(run=cmd_show)
