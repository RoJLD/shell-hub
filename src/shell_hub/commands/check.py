"""hub check: validate the stores."""

from __future__ import annotations

import argparse
from collections import Counter

from ..messages import t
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
    found += [t("{file}: {id}: see_also names {other}, which does not exist", file=r.source.name, id=r.id, other=other)
              for r in recipes for other in r.see_also if other not in known]
    for line in found:
        print(line)
    shells = Counter(s for r in recipes for s in FALLBACK if r.variant_for(s))
    verified = Counter(s for r in recipes for s in FALLBACK if r.is_verified(s))
    origin = Counter(r.store for r in recipes)
    print(t("{recipes} recipes, {problems} problems ({origin}; yours are in {folder})", recipes=len(recipes),
            problems=len(found), origin=", ".join(f"{n} {name}" for name, n in origin.items()), folder=store_dir()))
    for shell in ("bash", "zsh", "fish", "pwsh", "cmd", "nu"):
        print(t("  {shell}: {runnable} runnable, {verified} verified", shell=shell, runnable=shells[shell],
                verified=verified[shell]))
    copies = seed_copies([r for r in recipes if r.store == "personal"])
    if copies:
        print(t("{count} recipes of your store are copies of seeds, which upgrades cannot reach: run `hub init`",
                count=len(copies)))
    return 1 if found else 0


def register(sub) -> None:
    p = sub.add_parser("check", help="validate the stores")
    p.set_defaults(run=cmd_check)
