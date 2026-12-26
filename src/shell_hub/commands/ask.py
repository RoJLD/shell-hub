"""hub ask: a model proposes a new recipe, a person confirms."""

from __future__ import annotations

import argparse
import sys

import yaml

from .. import ask, refused, translate
from ..proposal import hidden
from ..store import (
    StoreError,
    load,
    load_file,
    save_file,
    store_dir,
)
from ._common import SHELLS, Tty, detect_shell, one_line
from .translate import NO, YES


def cmd_ask(args: argparse.Namespace) -> int:
    intent = " ".join(" ".join(args.intent).split())
    if not intent or hidden(intent):
        raise StoreError("say in a few words what the command must do")
    shells = list(dict.fromkeys(args.shell or ask.default_shells(detect_shell())))
    recipes = load()
    for r in ask.close_to(intent, recipes):
        print(f"hub: already in the store: {r.id}: {r.intent}", file=sys.stderr)
    if args.retry:
        for shell in shells:
            refused.forget(ask.about(intent), shell)
    translator = args.with_ or translate.default_translator()
    answer = translate.ask_model(ask.build_prompt(intent, shells), translator, f"for {', '.join(shells)}")
    recipe, seen, left_out = ask.read_answer(answer, intent, shells, {r.id for r in recipes})
    for line in left_out:
        print(f"hub: left out, {one_line(line)}", file=sys.stderr)
    if args.dry_run:
        print(yaml.safe_dump([recipe.to_dict()], allow_unicode=True, sort_keys=False, width=100), end="")
        return 0
    path = store_dir() / (args.file if args.file.endswith(".yaml") else args.file + ".yaml")
    tty = Tty()
    try:
        tty.say(f"{recipe.id}: {recipe.intent}")
        for name, spec in recipe.params.items():
            tty.say(f"  {{{{{name}}}}} default {spec.get('default', '(none)')}"
                    + (f", {spec['help']}" if spec.get("help") else ""))
        for shell, command in recipe.variants.items():
            tty.say(f"  [{shell}] {one_line(command)}")
            for note in seen[shell].notes(shell):
                tty.say(f"      {note}")
        if recipe.danger:
            tty.say("  marked as dangerous: deletes, overwrites or kills")
        if recipe.notes:
            tty.say(f"  {recipe.notes}")
        reply = (tty.ask("hub> record this recipe, not verified? [y]es, [n]o and never again, [Enter] later: ")
                 or "").lower()
    finally:
        tty.close()
    if reply in NO:
        for shell, command in recipe.variants.items():
            refused.remember(ask.about(intent), shell, command)
        print("nothing recorded: these commands will not be proposed again")
        return 1
    if reply not in YES:
        print("nothing recorded")
        return 1
    save_file(path, (load_file(path) if path.is_file() else []) + [recipe])
    print(f"added {recipe.id} to {path}; run it, then `hub verify {recipe.id}`")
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
