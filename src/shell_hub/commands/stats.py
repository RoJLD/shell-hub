"""hub stats: how often the picker is used."""

from __future__ import annotations

import argparse
from collections import Counter

from .. import usage


def cmd_stats(args: argparse.Namespace) -> int:
    entries = usage.entries()
    if not entries:
        print("no pick recorded yet")
        return 0
    days = Counter(e["at"][:10] for e in entries)
    print(f"{len(entries)} picks over {len(days)} days with use, first {min(days)}, last {max(days)}")
    print(f"{len(entries) / len(days):.1f} picks per day of use")
    for recipe_id, n in Counter(e["id"] for e in entries).most_common(10):
        print(f"{n:>5}  {recipe_id}")
    return 0


def register(sub) -> None:
    p = sub.add_parser("stats", help="how often the picker is used")
    p.set_defaults(run=cmd_stats)
