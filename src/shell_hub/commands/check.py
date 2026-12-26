"""hub check: validate the stores."""

from __future__ import annotations

import argparse
from collections import Counter

from ..store import (
    FALLBACK,
    load,
    problems,
    store_dir,
)
from .init import seed_copies


def cmd_check(args: argparse.Namespace) -> int:
    found: list[str] = []
    recipes = load(broken=found)
    found += problems(recipes)
    known = {r.id for r in load(hidden=True, broken=[])}
    found += [f"{r.source.name}: {r.id}: see_also names {other}, which does not exist"
              for r in recipes for other in r.see_also if other not in known]
    for line in found:
        print(line)
    shells = Counter(s for r in recipes for s in FALLBACK if r.variant_for(s))
    verified = Counter(s for r in recipes for s in FALLBACK if r.is_verified(s))
    origin = Counter(r.store for r in recipes)
    print(f"{len(recipes)} recipes, {len(found)} problems ({', '.join(f'{n} {name}' for name, n in origin.items())}; "
          f"yours are in {store_dir()})")
    for shell in ("bash", "zsh", "fish", "pwsh", "cmd", "nu"):
        print(f"  {shell}: {shells[shell]} runnable, {verified[shell]} verified")
    copies = seed_copies([r for r in recipes if r.store == "personal"])
    if copies:
        print(f"{len(copies)} recipes of your store are copies of seeds, which upgrades cannot reach: run `hub init`")
    return 1 if found else 0


def register(sub) -> None:
    p = sub.add_parser("check", help="validate the stores")
    p.set_defaults(run=cmd_check)
