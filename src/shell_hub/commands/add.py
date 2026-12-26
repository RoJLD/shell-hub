"""hub add: add a recipe."""

from __future__ import annotations

import argparse

from ..secrets import looks_secret
from ..store import (
    Recipe,
    StoreError,
    load,
    load_file,
    problems,
    save_file,
    store_dir,
)
from ._common import values


def cmd_add(args: argparse.Namespace) -> int:
    variants = {s: getattr(args, s) for s in ("any", "bash", "zsh", "fish", "pwsh", "cmd", "nu") if getattr(args, s)}
    params = {}
    for name, value in values(args.param).items():
        params[name] = {"default": value} if value else {}
    recipe = Recipe(id=args.id, intent=args.intent, variants=variants, tags=args.tag or [], params=params,
                    danger=args.danger, notes=args.notes or "")
    path = store_dir() / (args.file if args.file.endswith(".yaml") else args.file + ".yaml")
    recipe.source = path
    existing = load()
    if any(looks_secret(v) for v in variants.values()) and not args.force:
        raise StoreError("a variant looks like it holds a secret: replace it with a {{parameter}}, or pass --force")
    found = [p for p in problems(existing + [recipe]) if f": {recipe.id}:" in p and "secret" not in p]
    if found:
        raise StoreError("; ".join(found))
    in_file = load_file(path) if path.is_file() else []
    save_file(path, in_file + [recipe])
    print(f"added {recipe.id} to {path}")
    return 0


def register(sub) -> None:
    p = sub.add_parser("add", help="add a recipe to the store")
    p.add_argument("id")
    p.add_argument("intent")
    for shell in ("any", "bash", "zsh", "fish", "pwsh", "cmd", "nu"):
        p.add_argument(f"--{shell}", metavar="COMMAND")
    p.add_argument("-t", "--tag", action="append")
    p.add_argument("-p", "--param", action="append", metavar="name=default")
    p.add_argument("--danger", action="store_true", help="the command deletes or overwrites")
    p.add_argument("--notes")
    p.add_argument("--file", default="local", help="file of the store to add to (default: local.yaml)")
    p.add_argument("--force", action="store_true", help="add even when a variant looks like a secret")
    p.set_defaults(run=cmd_add)
