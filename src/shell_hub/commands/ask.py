"""hub ask: a model proposes a new recipe, a person confirms."""

from __future__ import annotations

import argparse
import sys

import yaml

from .. import ask, refused, translate
from ..messages import t
from ..proposal import hidden
from ..store import (
    StoreError,
    load,
    put,
    store_file,
)
from ._common import SHELLS, Tty, detect_shell, one_line
from .translate import NO, YES


def cmd_ask(args: argparse.Namespace) -> int:
    intent = " ".join(" ".join(args.intent).split())
    if not intent or hidden(intent):
        raise StoreError(t("say in a few words what the command must do"))
    shells = list(dict.fromkeys(args.shell or ask.default_shells(detect_shell())))
    store_file(args.file)  # a wrong name is said before the wait
    recipes = load(hidden=True)
    for r in ask.close_to(intent, recipes):
        print(t("hub: already in the store: {id}: {intent}", id=r.id, intent=r.intent), file=sys.stderr)
    if args.retry:
        for shell in shells:
            refused.forget(ask.about(intent), shell)
    translator = args.with_ or translate.default_translator()
    answer = translate.ask_model(ask.build_prompt(intent, shells), translator, t("for {shells}", shells=", ".join(shells)))
    recipe, seen, left_out = ask.read_answer(answer, intent, shells, {n for r in recipes for n in (r.id, *r.aliases)})
    for line in left_out:
        print(t("hub: left out, {line}", line=one_line(line)), file=sys.stderr)
    if args.dry_run:
        print(yaml.safe_dump([recipe.to_dict()], allow_unicode=True, sort_keys=False, width=100), end="")
        return 0
    tty = Tty()
    try:
        tty.say(f"{recipe.id}: {recipe.intent}")
        for name, spec in recipe.params.items():
            tty.say(f"  {{{{{name}}}}} " + t("default {default}", default=spec.get("default", t("(none)")))
                    + (f", {spec['help']}" if spec.get("help") else ""))
        for shell, command in recipe.variants.items():
            tty.say(f"  [{shell}] {one_line(command)}")
            for note in seen[shell].notes(shell):
                tty.say(f"      {note}")
        if recipe.danger:
            tty.say(t("  marked as dangerous: deletes, overwrites or kills"))
        if recipe.notes:
            tty.say(f"  {recipe.notes}")
        reply = (tty.ask(t("hub> record this recipe, not verified? [y]es, [n]o and never again, [Enter] later: "))
                 or "").lower()
    finally:
        tty.close()
    if reply in NO:
        for shell, command in recipe.variants.items():
            refused.remember(ask.about(intent), shell, command)
        print(t("nothing recorded: these commands will not be proposed again"))
        return 1
    if reply not in YES:
        print(t("nothing recorded"))
        return 1
    print(t("added {id} to {path}; run it, then `hub verify {id}`", id=recipe.id, path=put(recipe, args.file)))
    return 0


def register(sub) -> None:
    p = sub.add_parser("ask", help="ask a model for a new recipe, then confirm")
    p.add_argument("intent", nargs="+", help="what the command must do, in your words")
    p.add_argument("--shell", action="append", choices=SHELLS,
                   help="a shell to write for, repeatable (default: yours, bash, pwsh and cmd)")
    p.add_argument("--with", dest="with_", metavar="TRANSLATOR",
                   help="anthropic, or a command that reads stdin (default: $HUB_TRANSLATOR)")
    p.add_argument("--file", default="local", help="file of the store to add to (default: local.yaml)")
    p.add_argument("--retry", action="store_true", help="forget what was refused before for the same words")
    p.add_argument("--dry-run", action="store_true", help="print the recipe, record nothing")
    p.set_defaults(run=cmd_ask)
