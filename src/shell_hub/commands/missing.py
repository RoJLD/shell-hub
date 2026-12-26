"""hub missing: recipes with no spelling for a shell."""

from __future__ import annotations

import argparse
import sys

from ..messages import t
from ._common import SHELLS, detect_shell, load_checked


def cmd_missing(args: argparse.Namespace) -> int:
    shell = args.shell or detect_shell()
    missing = [r for r in load_checked() if r.variant_for(shell) is None]
    for r in missing:
        print(t("{id:<24} {intent}  (has: {variants})", id=r.id, intent=r.intent, variants=', '.join(r.variants)))
    print(t("{count} recipes have no spelling for {shell}", count=len(missing), shell=shell), file=sys.stderr)
    return 0


def register(sub) -> None:
    p = sub.add_parser("missing", help="recipes with no spelling for a shell")
    p.add_argument("--shell", choices=SHELLS)
    p.set_defaults(run=cmd_missing)
