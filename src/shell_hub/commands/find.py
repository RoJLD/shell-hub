"""hub find: search recipes."""

from __future__ import annotations

import argparse

from .. import usage
from ..search import rank
from ._common import SHELLS, detect_shell, load_checked, one_line


def cmd_find(args: argparse.Namespace) -> int:
    shell = args.shell or detect_shell()
    recipes = load_checked() if args.all else [r for r in load_checked() if r.variant_for(shell)]
    ranked = rank(" ".join(args.words), recipes, None if args.all else shell, usage.counts())
    for r in ranked:
        found = r.variant_for(shell)
        mark = "✓" if shell in r.verified else " "
        print(f"{r.id:<24} {mark} {r.intent}")
        print(f"{'':<27}{one_line(found[1]) if found else '(no spelling for ' + shell + ')'}")
    return 0 if ranked else 1


def register(sub) -> None:
    p = sub.add_parser("find", help="search recipes; prints each match with this shell's spelling")
    p.add_argument("words", nargs="*")
    p.add_argument("--shell", choices=SHELLS)
    p.add_argument("--all", action="store_true", help="also recipes this shell cannot run")
    p.set_defaults(run=cmd_find)
