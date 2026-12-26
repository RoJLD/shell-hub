"""hub show: one recipe, every spelling."""

from __future__ import annotations

import argparse

from ..messages import t
from ..store import (
    FALLBACK,
    SYSTEMS,
    Recipe,
    lookup,
)
from ._common import SHELLS, detect_shell, load_checked, values


def _describe(name: str, recipe: Recipe) -> str:
    spec = recipe.params[name]
    line = t("param {name}: default {default}", name=name, default=spec.get("default", t("(none)")))
    if recipe.fixed_choices(name):
        line += t(", one of {values}", values=' | '.join(recipe.fixed_choices(name)))
    if spec.get("choices_from"):
        line += t(", values offered by `{command}`", command=spec['choices_from'])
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
        print(t("also called: {aliases}", aliases=', '.join(recipe.aliases)))
    if recipe.tags:
        print(t("tags: {tags}", tags=', '.join(recipe.tags)))
    if recipe.store != "personal" or recipe.hides:
        print(t("from: {store}, in place of the one from {others}", store=recipe.store, others=", ".join(recipe.hides))
              if recipe.hides else t("from: {store}", store=recipe.store))
    for key, tools in recipe.needs.items():
        print(t("needs in {key}: {tools}", key=key, tools=", ".join(tools)) if key
              else t("needs: {tools}", tools=", ".join(tools)))
    for name in recipe.params:
        print(_describe(name, recipe))
    for key, command in recipe.variants.items():
        if not command.strip():
            print(t("\n[{key}] nothing on this system", key=key))
            continue
        base, _, system = key.partition("@")
        # each (shell, system) this spelling serves, and whether someone saw it work there
        runs = [(s, on) for s in FALLBACK for on in ([system] if system else ["", *SYSTEMS])
                if recipe.variant_for(s, on) == (key, command)]
        checked = list(dict.fromkeys(recipe.mark_for(s, on) for s, on in runs if recipe.is_verified(s, on)))
        print(f"\n[{key}] " + (t("verified in {shells}", shells=", ".join(checked)) if checked
                               else t("not verified")))
        print(command)
    if recipe.danger:
        print(t("\ndanger: deletes or overwrites"))
    if recipe.notes:
        print(f"\n{recipe.notes}")
    related = [r for r in recipes if r.id in recipe.see_also]
    if related:
        print(t("\nsee also:"))
        for r in related:
            print(f"  {r.id:<24} {r.intent}")
    return 0


def register(sub) -> None:
    p = sub.add_parser("show", help="one recipe, every spelling; with --shell or -p, the command alone")
    p.add_argument("id", help="its id or one of its aliases")
    p.add_argument("--shell", choices=SHELLS)
    p.add_argument("-p", "--param", action="append", metavar="name=value")
    p.set_defaults(run=cmd_show)
