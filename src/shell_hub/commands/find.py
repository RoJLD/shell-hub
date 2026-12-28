"""hub find: search recipes."""

from __future__ import annotations

import argparse
import sys

from .. import project, usage
from ..messages import t
from ..search import rank
from ..store import usable
from ._common import SHELLS, detect_shell, load_checked, one_line


def cmd_find(args: argparse.Namespace) -> int:
    shell = args.shell or detect_shell()
    recipes, lacking = load_checked(), []
    if not args.all:
        recipes, lacking = usable(recipes, shell)
    words = " ".join(args.words)
    ranked = rank(words, recipes, None if args.all else shell, usage.order(recipes))
    for r in ranked:
        found = r.variant_for(shell)
        mark = "✓" if r.is_verified(shell) else " "
        print(f"{r.id:<24} {mark} {r.intent}")
        print(f"{'':<27}" + (one_line(found[1]) if found else t("(no spelling for {shell})", shell=shell)))
    left_out = rank(words, lacking, shell)
    if left_out:
        tools = sorted({tool for r in left_out for tool in r.missing_tools(shell)})
        print(t("{count} more need a program not found here ({tools}): --all shows them", count=len(left_out),
                tools=", ".join(tools)), file=sys.stderr)
    elif not ranked:  # nothing for these words here: a recipe to write one day
        usage.record_empty(words, shell)
        others = [] if args.all else rank(words, load_checked())
        print(t("nothing matches « {query} » for {shell}", query=words, shell=shell)
              + (t("; --all shows {count} for other shells", count=len(others)) if others else ""), file=sys.stderr)
    unread = project.notice()
    if unread:
        print(unread, file=sys.stderr)
    return 0 if ranked else 1


def register(sub) -> None:
    p = sub.add_parser("find", help="search recipes; prints each match with this shell's spelling")
    p.add_argument("words", nargs="*")
    p.add_argument("--shell", choices=SHELLS)
    p.add_argument("--all", action="store_true",
                   help="also recipes this shell cannot run, or whose program is not installed")
    p.set_defaults(run=cmd_find)
