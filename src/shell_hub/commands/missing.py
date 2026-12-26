"""hub missing: recipes with no spelling for a shell."""

from __future__ import annotations

import argparse
import sys

from ._common import SHELLS, detect_shell, load_checked


def cmd_missing(args: argparse.Namespace) -> int:
    shell = args.shell or detect_shell()
    missing = [r for r in load_checked() if r.variant_for(shell) is None]
    for r in missing:
        print(f"{r.id:<24} {r.intent}  (has: {', '.join(r.variants)})")
    print(f"{len(missing)} recipes have no spelling for {shell}", file=sys.stderr)
    return 0


def register(sub) -> None:
    p = sub.add_parser("missing", help="recipes with no spelling for a shell")
    p.add_argument("--shell", choices=SHELLS)
    p.set_defaults(run=cmd_missing)
