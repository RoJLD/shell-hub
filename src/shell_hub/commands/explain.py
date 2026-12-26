"""hub explain: what a command does, option by option."""

from __future__ import annotations

import argparse
import sys

from .. import danger, explain, translate
from ..messages import t
from ..proposal import hidden
from ..store import FALLBACK, StoreError, load, lookup
from ._common import SHELLS, detect_shell


def cmd_explain(args: argparse.Namespace) -> int:
    shell = args.shell or detect_shell()
    text = sys.stdin.read().strip() if args.command_or_id == "-" else args.command_or_id.strip()
    if not text:
        raise StoreError(t("nothing to explain"))
    try:
        recipe = lookup(load(), text)
    except StoreError:
        recipe = None
    if recipe:
        found = recipe.variant_for(shell)
        if found is None and not args.shell:  # no spelling for the shell in use: any of them says what it does
            shell = next((s for s in FALLBACK if recipe.variant_for(s)), shell)
            found = recipe.variant_for(shell)
        if found is None:
            raise StoreError(t("{id} has no spelling for {shell}", id=recipe.id, shell=shell))
        command = found[1]
        print(f"[{shell}] {command}\n")
    else:
        command = text
    translator = args.with_ or translate.default_translator()
    answer = explain.tidy(translate.ask_model(explain.build_prompt(command, shell, recipe), translator,
                                              t("to explain this command")))
    if not answer:
        raise StoreError(t("the model gave no explanation"))
    print(answer)
    sys.stdout.flush()
    left = explain.not_explained(command, shell, answer)
    if left:
        print(t("hub: the explanation says nothing of {left}", left=', '.join(left)), file=sys.stderr)
    if hidden(command):
        print(t("hub: careful: this command holds characters a terminal does not show"), file=sys.stderr)
    effects = danger.guess(command, shell)
    if effects:
        print(t("hub: careful: this command {effects}", effects=danger.said(effects)), file=sys.stderr)
    return 0


def register(sub) -> None:
    p = sub.add_parser("explain", help="ask a model what a command does, option by option")
    p.add_argument("command_or_id", metavar="COMMAND",
                   help="a command between quotes, a recipe id, or - to read it from stdin")
    p.add_argument("--shell", choices=SHELLS, help="the shell it is written for (default: yours)")
    p.add_argument("--with", dest="with_", metavar="TRANSLATOR",
                   help="anthropic, or a command that reads stdin (default: $HUB_TRANSLATOR)")
    p.set_defaults(run=cmd_explain)
