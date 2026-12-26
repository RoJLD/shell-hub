"""hub history: sort a history file."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .. import history
from ..store import (
    StoreError,
    load,
)
from ._common import SHELLS, detect_shell


def cmd_history(args: argparse.Namespace) -> int:
    shell = args.shell or detect_shell()
    path = Path(args.file) if args.file else history.history_file(shell)
    if path is None or not path.is_file():
        raise StoreError(f"no history file found for {shell}: pass --file")
    found = history.sort_history(path, args.recent)
    known = {" ".join(c.split()) for r in load() for c in r.variants.values()}
    total = found.read

    def age(seen: history.Seen) -> str:
        back = total - seen.last
        return "just now" if back < 20 else f"{back} lines ago"

    commands = [c for c in history.ordered(found.commands, args.sort) if c.count >= args.min_count]
    print(f"Commands, sorted by {args.sort} (= already a recipe)")
    for c in commands[: args.top]:
        mark = "=" if c.text in known else " "
        print(f"{c.count:>5} {mark} {c.text}")
        print(f"        last used {age(c)}")
    if not commands:
        print("      none typed at least", args.min_count, "times")
    places = history.ordered(found.places, args.sort)
    if places:
        moves = sum(p.count for p in places)
        print(f"\nPlaces: {moves} moves to {len(places)} folders. A bookmark serves these better than a recipe.")
        for p in places[: args.places]:
            print(f"{p.count:>5}   {p.text}")
            print(f"        last used {age(p)}")
    if found.tools:
        lines = sum(t.count for t in found.tools)
        print(f"\nLeft out: {lines} lines that an editor, an agent or a virtual environment writes by itself.")
        if args.tools:
            for t in history.ordered(found.tools, "count"):
                print(f"{t.count:>5}   {t.text}")
    span = f"the last {total} lines" if args.recent else f"{total} lines"
    print(f"{span} read from {path}, {found.dropped} dropped as possible secrets; nothing was written",
          file=sys.stderr)
    return 0


def register(sub) -> None:
    p = sub.add_parser("history", help="sort a history file: commands worth keeping, places, tool noise; writes nothing")
    p.add_argument("--shell", choices=SHELLS)
    p.add_argument("--file")
    p.add_argument("--top", type=int, default=25, help="how many commands to show")
    p.add_argument("--min-count", type=int, default=2)
    p.add_argument("--sort", choices=("score", "count", "recent"), default="score",
                   help="score: often and still in use (default); count: most often; recent: last used first")
    p.add_argument("--recent", type=int, metavar="LINES", help="read only the last LINES of the file")
    p.add_argument("--places", type=int, default=8, help="how many folders to show")
    p.add_argument("--tools", action="store_true", help="show the lines left out as written by tools")
    p.set_defaults(run=cmd_history)
