"""hub find: search recipes."""

from __future__ import annotations

import argparse
import sys

from .. import usage
from ..search import rank
from ..store import usable
from ._common import SHELLS, detect_shell, load_checked, one_line


def cmd_find(args: argparse.Namespace) -> int:
    shell = args.shell or detect_shell()
    recipes, lacking = load_checked(), []
    if not args.all:
        recipes, lacking = usable(recipes, shell)
    words = " ".join(args.words)
    ranked = rank(words, recipes, None if args.all else shell, usage.counts())
    for r in ranked:
        found = r.variant_for(shell)
        mark = "✓" if r.is_verified(shell) else " "
        print(f"{r.id:<24} {mark} {r.intent}")
        print(f"{'':<27}{one_line(found[1]) if found else '(no spelling for ' + shell + ')'}")
    left_out = rank(words, lacking, shell)
    if left_out:
        tools = sorted({tool for r in left_out for tool in r.missing_tools(shell)})
        print(f"{len(left_out)} more need a program not found here ({', '.join(tools)}): --all shows them",
              file=sys.stderr)
    elif not ranked:  # nothing for these words anywhere: a recipe to write one day
        usage.record_empty(words, shell)
    return 0 if ranked else 1


def register(sub) -> None:
    p = sub.add_parser("find", help="search recipes; prints each match with this shell's spelling")
    p.add_argument("words", nargs="*")
    p.add_argument("--shell", choices=SHELLS)
    p.add_argument("--all", action="store_true",
                   help="also recipes this shell cannot run, or whose program is not installed")
    p.set_defaults(run=cmd_find)
