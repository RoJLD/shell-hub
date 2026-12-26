"""hub translate: ask a model for a spelling, then confirm."""

from __future__ import annotations

import argparse
import sys

from .. import translate
from ..store import (
    StoreError,
    load_file,
    save_file,
)
from ._common import SHELLS, Tty, find, load_checked, one_line


def cmd_translate(args: argparse.Namespace) -> int:
    target = args.to
    recipe = find(load_checked(), args.id)
    if target in recipe.variants and not args.replace:
        raise StoreError(f"{recipe.id} already has a {target} spelling: pass --replace to propose another")
    proposal = translate.propose(recipe, target, args.with_)
    found = translate.check(recipe, target, proposal)
    if found:
        if proposal and proposal.upper() != translate.NONE:
            print(proposal, file=sys.stderr)
        raise StoreError("; ".join(found))
    if args.dry_run:
        print(proposal)
        return 0
    tty = Tty()
    try:
        tty.say(f"{recipe.id}: {recipe.intent}")
        for shell, command in recipe.variants.items():
            tty.say(f"  [{shell}] {one_line(command)}")
        tty.say(f"  [{target}] proposed:")
        tty.say(f"      {one_line(proposal)}")
        answer = tty.ask("hub> record this spelling, not verified? [y/N] ")
    finally:
        tty.close()
    if (answer or "").lower() not in ("y", "yes", "o", "oui"):
        print("nothing recorded")
        return 1
    in_file = load_file(recipe.source)
    for r in in_file:
        if r.id == recipe.id:
            r.variants[target] = proposal
            r.verified = [s for s in r.verified if r.variant_for(s) and r.variant_for(s)[0] != target]
    save_file(recipe.source, in_file)
    print(f"{recipe.id}: {target} spelling recorded; run it, then `hub verify {recipe.id} --shell {target}`")
    return 0


def register(sub) -> None:
    p = sub.add_parser("translate", help="ask a model for a recipe's spelling in another shell, then confirm")
    p.add_argument("id")
    p.add_argument("--to", required=True, choices=SHELLS)
    p.add_argument("--with", dest="with_", metavar="TRANSLATOR",
                   help="anthropic, or a command that reads stdin (default: $HUB_TRANSLATOR)")
    p.add_argument("--replace", action="store_true", help="propose again for a shell that has a spelling")
    p.add_argument("--dry-run", action="store_true", help="print the proposal, record nothing")
    p.set_defaults(run=cmd_translate)
