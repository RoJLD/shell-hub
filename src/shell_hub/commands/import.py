"""hub import: add the recipes of an exported file."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..messages import t
from ..store import (
    StoreError,
    load,
    load_file,
    new_problems,
    parse,
    put,
    store_file,
)
from ._common import one_line


def cmd_import(args: argparse.Namespace) -> int:
    if args.path == "-":
        incoming = parse(sys.stdin.read(), Path(t("standard input")))
    else:
        incoming = load_file(Path(args.path))
    if not incoming:
        raise StoreError(t("{path}: no recipe there", path=args.path))
    store_file(args.file)
    current = {r.id: r for r in load(hidden=True)}
    taken, skipped = [], []
    for r in incoming:
        r.verified = []  # seen working on another machine, not on this one
        (skipped if r.id in current and not args.replace else taken).append(r)
    asks = [f"{r.id}: {spec['choices_from']}" for r in taken for spec in r.params.values() if spec.get("choices_from")]
    if asks and not args.allow_commands:
        raise StoreError(t("these recipes make the hub run a command to offer values; read them, then pass "
                           "--allow-commands: ") + "; ".join(asks))
    others = [r for r in current.values() if r.id not in {new.id for new in taken}]
    found = new_problems(others, [*others, *taken])
    if found:
        raise StoreError(t("nothing imported: ") + "; ".join(found))
    for r in taken:
        print(f"{r.id:<24} {r.intent}" + ("  " + t("(danger: deletes or overwrites)") if r.danger else ""))
        for key, command in r.variants.items():
            print(f"    [{key}] {one_line(command)}")
        if not args.dry_run:
            put(r, args.file)
    for r in skipped:
        print(t("{id:<24} left out: {store} already has it (--replace to take this one)", id=r.id,
                store=current[r.id].store))
    counted = {"taken": len(taken), "skipped": len(skipped)}
    print(t("{taken} recipes would be imported, {skipped} left out; none is verified here yet", **counted)
          if args.dry_run else
          t("{taken} recipes imported, {skipped} left out; none is verified here yet", **counted))
    return 0


def register(sub) -> None:
    p = sub.add_parser("import", help="add the recipes of an exported file to your store")
    p.add_argument("path", help="the file, or - for standard input")
    p.add_argument("--file", default="local", help="file of the store to add to (default: local.yaml)")
    p.add_argument("--replace", action="store_true", help="take the file's version of a recipe you already have")
    p.add_argument("--allow-commands", action="store_true",
                   help="accept recipes whose values come from a command the hub runs")
    p.add_argument("--dry-run", action="store_true", help="show what would be imported, write nothing")
    p.set_defaults(run=cmd_import)
