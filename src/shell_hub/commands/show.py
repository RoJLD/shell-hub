"""hub show: one recipe, every spelling."""

from __future__ import annotations

import argparse

from ..store import (
    FALLBACK,
    SYSTEMS,
    Recipe,
    lookup,
)
from ._common import SHELLS, detect_shell, load_checked, values


def _describe(name: str, recipe: Recipe) -> str:
    spec = recipe.params[name]
    line = f"param {name}: default {spec.get('default', '(none)')}"
    if recipe.fixed_choices(name):
        line += f", one of {' | '.join(recipe.fixed_choices(name))}"
    if spec.get("choices_from"):
        line += f", values offered by `{spec['choices_from']}`"
    return line + (f", {spec['help']}" if spec.get("help") else "")


def cmd_show(args: argparse.Namespace) -> int:
    recipes = load_checked()
    recipe = lookup(recipes, args.id)
    if args.shell or args.param:
        shell = args.shell or detect_shell()
        print(recipe.render(shell, values(args.param)))
        return 0
    print(f"{recipe.id}: {recipe.intent}")
    if recipe.aliases:
        print(f"also called: {', '.join(recipe.aliases)}")
    if recipe.tags:
        print(f"tags: {', '.join(recipe.tags)}")
    if recipe.store != "personal" or recipe.hides:
        print(f"from: {recipe.store}" + (f", in place of the one from {', '.join(recipe.hides)}" if recipe.hides else ""))
    for key, tools in recipe.needs.items():
        print(f"needs{f' in {key}' if key else ''}: {', '.join(tools)}")
    for name in recipe.params:
        print(_describe(name, recipe))
    for key, command in recipe.variants.items():
        if not command.strip():
            print(f"\n[{key}] nothing on this system")
            continue
        base, _, system = key.partition("@")
        # each (shell, system) this spelling serves, and whether someone saw it work there
        runs = [(s, on) for s in FALLBACK for on in ([system] if system else ["", *SYSTEMS])
                if recipe.variant_for(s, on) == (key, command)]
        checked = list(dict.fromkeys(recipe.mark_for(s, on) for s, on in runs if recipe.is_verified(s, on)))
        print(f"\n[{key}] " + (f"verified in {', '.join(checked)}" if checked else "not verified"))
        print(command)
    if recipe.danger:
        print("\ndanger: deletes or overwrites")
    if recipe.notes:
        print(f"\n{recipe.notes}")
    related = [r for r in recipes if r.id in recipe.see_also]
    if related:
        print("\nsee also:")
        for r in related:
            print(f"  {r.id:<24} {r.intent}")
    return 0


def register(sub) -> None:
    p = sub.add_parser("show", help="one recipe, every spelling; with --shell or -p, the command alone")
    p.add_argument("id", help="its id or one of its aliases")
    p.add_argument("--shell", choices=SHELLS)
    p.add_argument("-p", "--param", action="append", metavar="name=value")
    p.set_defaults(run=cmd_show)
