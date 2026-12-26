"""hub check: validate the store."""

from __future__ import annotations

import argparse
from collections import Counter

from ..store import (
    FALLBACK,
    load,
    problems,
    store_dir,
)


def cmd_check(args: argparse.Namespace) -> int:
    recipes = load()
    found = problems(recipes)
    for line in found:
        print(line)
    shells = Counter(s for r in recipes for s in FALLBACK if r.variant_for(s))
    verified = Counter(s for r in recipes for s in r.verified)
    print(f"{len(recipes)} recipes in {store_dir()}, {len(found)} problems")
    for shell in ("bash", "pwsh", "cmd"):
        print(f"  {shell}: {shells[shell]} runnable, {verified[shell]} verified")
    return 1 if found else 0


def register(sub) -> None:
    p = sub.add_parser("check", help="validate the store")
    p.set_defaults(run=cmd_check)
