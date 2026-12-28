"""hub stats: how often the picker is used, for what, and what it lacks."""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timedelta

from .. import tldr, usage
from ..messages import t
from ..store import (
    StoreError,
    load,
)
from ._common import SHELLS

GATE_DAYS = 30
GATE_PICKS = 1.0  # a day, on average, days without use included
GATE_RECIPES = 20


def _gate() -> int:
    """Gate G1 of docs/specs: one pick a day on average over 30 days, and 20 recipes added."""
    # A personal version of a seed or of a team recipe is a change, not an addition; nor is one of a tldr page.
    added = sum(r.store == "personal" and not r.hides and not tldr.imported(r) for r in load())
    entries = usage.entries()
    today = datetime.now().astimezone().date()
    days = [usage.day(e) for e in entries]
    since = min(days, default=today)
    elapsed = (today - since).days + 1 if days else 0
    span = min(elapsed, GATE_DAYS)
    window = [d for d in days if d > today - timedelta(days=GATE_DAYS)]
    average = len(window) / span if span else 0.0
    print(t("Gate G1, over {days} days", days=GATE_DAYS))
    first = max(since, today - timedelta(days=GATE_DAYS - 1))
    print(t("  days measured   {span} of {total}, since {day}", span=span, total=GATE_DAYS, day=first) if days
          else t("  days measured   {span} of {total}, they start with the first pick", span=span, total=GATE_DAYS))
    print(t("  picks a day     {average:.2f}  (needs {needed:g})  {picks} picks", average=average, needed=GATE_PICKS,
            picks=len(window)))
    print(t("  days with use   {used} of {span}", used=len(set(window)), span=span))
    print(t("  recipes added   {added}  (needs {needed})  yours, not the seeds", added=added, needed=GATE_RECIPES))
    if elapsed < GATE_DAYS:
        print(t("too early to decide: {days} days left to measure", days=GATE_DAYS - elapsed))
    elif average >= GATE_PICKS and added >= GATE_RECIPES:
        print(t("G1 holds"))
    else:
        print(t("G1 does not hold"))
    return 0


def _never(entries: list[dict], shell: str | None) -> int:
    picked = {e["id"] for e in entries}
    never = [r for r in load() if r.id not in picked and (shell is None or r.variant_for(shell))]
    for r in never:
        print(f"{r.id:<24} {r.intent}")
    print(t("{count} recipes never picked in {shell}", count=len(never), shell=shell) if shell
          else t("{count} recipes never picked", count=len(never)))
    return 0


def _empty(shell: str | None) -> int:
    found = [e for e in usage.empty_searches() if shell is None or e.get("shell") == shell]
    if not found:
        print(t("no search without a result recorded"))
        return 0
    counts = Counter(e["query"].lower() for e in found)
    print(t("{count} searches found nothing: each may be a recipe to add", count=len(found)))
    for query, n in counts.most_common():
        print(f"{n:>5}  {query}")
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    if args.prune is not None:
        if args.prune < 0:
            raise StoreError(t("--prune expects a number of days, 0 to forget everything"))
        print(t("{count} entries older than {days} days forgotten", count=usage.prune(args.prune), days=args.prune))
        return 0
    if args.gate:
        return _gate()
    if args.empty:
        return _empty(args.shell)
    entries = [e for e in usage.entries() if args.shell is None or e.get("shell") == args.shell]
    if args.never:
        return _never(entries, args.shell)
    if not entries:
        print(t("no pick recorded yet in {shell}", shell=args.shell) if args.shell else t("no pick recorded yet"))
    else:
        days = Counter(usage.day(e) for e in entries)
        print(t("{picks} picks over {days} days with use, first {first}, last {last}", picks=len(entries),
                days=len(days), first=min(days), last=max(days)))
        print(t("{average:.1f} picks per day of use", average=len(entries) / len(days)))
        by_shell: dict[str, Counter] = {}
        for e in entries:
            by_shell.setdefault(str(e.get("shell") or "?"), Counter())[e["id"]] += 1
        for shell, picks in sorted(by_shell.items(), key=lambda pair: (-sum(pair[1].values()), pair[0])):
            print(t("\n{shell}: {count} picks", shell=shell, count=sum(picks.values())))
            for recipe_id, n in picks.most_common(args.top):
                print(f"{n:>5}  {recipe_id}")
    recipes = load()
    picked = {e["id"] for e in entries}
    never = sum(r.id not in picked and (args.shell is None or r.variant_for(args.shell) is not None) for r in recipes)
    empty = sum(args.shell is None or e.get("shell") == args.shell for e in usage.empty_searches())
    print(t("\n{never} recipes never picked (--never), {empty} searches found nothing (--empty)", never=never,
            empty=empty))
    return 0


def register(sub) -> None:
    p = sub.add_parser("stats", help="how often the picker is used, for what, and what it lacks")
    p.add_argument("--shell", choices=SHELLS, help="only what was done in this shell")
    p.add_argument("--top", type=int, default=10, help="how many recipes to show for each shell")
    what = p.add_mutually_exclusive_group()
    what.add_argument("--gate", action="store_true", help="the report of gate G1: 30 days, picks a day, recipes added")
    what.add_argument("--never", action="store_true", help="the recipes nobody picked")
    what.add_argument("--empty", action="store_true", help="the searches that found nothing")
    what.add_argument("--prune", type=int, metavar="DAYS", help="forget what is older than DAYS days (0: everything)")
    p.set_defaults(run=cmd_stats)
