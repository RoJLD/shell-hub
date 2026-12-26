"""hub export: a set of recipes as one file."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..messages import t
from ..store import (
    StoreError,
    dump,
    load,
    lookup,
    problems,
)


def cmd_export(args: argparse.Namespace) -> int:
    recipes = load()
    if args.ids:
        chosen = [lookup(recipes, name) for name in args.ids]
        chosen = [r for i, r in enumerate(chosen) if r not in chosen[:i]]
    else:
        chosen = [r for r in recipes if args.all or r.store == "personal"]
    if args.tag:
        chosen = [r for r in chosen if set(args.tag) & set(r.tags)]
    if not chosen:
        raise StoreError(t("no recipe to export: name some, or pass --all to take those of the seeds and teams too"))
    leaks = [p for p in problems(chosen) if "secret" in p]
    if leaks:
        raise StoreError("; ".join(leaks))
    text = dump(chosen)
    if args.output:
        path = Path(args.output)
        if path.exists() and not args.force:
            raise StoreError(t("{path} is already there: pass --force to replace it", path=path))
        try:
            path.write_text(text, encoding="utf-8", newline="\n")
        except OSError as exc:
            raise StoreError(f"{path}: {exc}") from exc
        print(t("{count} recipes written to {path}", count=len(chosen), path=path))
    else:
        sys.stdout.write(text)
    return 0


def register(sub) -> None:
    p = sub.add_parser("export", help="write recipes (yours by default) as one file to pass on")
    p.add_argument("ids", nargs="*")
    p.add_argument("-t", "--tag", action="append", help="only the recipes with this tag")
    p.add_argument("--all", action="store_true", help="also the recipes of the seeds and of teams")
    p.add_argument("-o", "--output", metavar="FILE",
                   help="file to write (default: standard output; use this in PowerShell 5.1, whose > is not UTF-8)")
    p.add_argument("--force", action="store_true", help="replace the file when it exists")
    p.set_defaults(run=cmd_export)
