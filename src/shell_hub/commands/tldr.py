"""hub tldr: recipes made from the pages of tldr-pages."""

from __future__ import annotations

import argparse
import sys

from .. import tldr
from ..messages import LANGUAGES, language, t
from ..store import Recipe, StoreError, load, new_problems
from ._common import one_line


def _show(recipes: list[Recipe]) -> None:
    for r in recipes:
        print(f"{r.id:<24} {r.intent}" + ("  " + t("(danger: deletes or overwrites)") if r.danger else ""))
        for key, command in r.variants.items():
            print(f"    [{key}] {one_line(command)}")


def _list() -> int:
    held = tldr.pages()
    for page, recipes in held.items():
        print(f"{page:<24} {len(recipes)}")
    print(t("{count} tldr pages imported, in {folder}", count=len(held), folder=tldr.folder()) if held
          else t("no tldr page imported yet: `hub tldr tar` takes the one of tar"))
    return 0


def _remove(names: list[str]) -> int:
    code = 0
    for page in names:
        if tldr.remove(page):
            print(t("{page}: removed", page=page))
        else:
            print(t("{page}: not imported", page=page), file=sys.stderr)
            code = 1
    return code


def cmd_tldr(args: argparse.Namespace) -> int:
    names = list(dict.fromkeys(tldr.page_name(p) for p in args.page))
    if not names:
        if args.remove or args.dry_run:
            raise StoreError(t("name at least one page"))
        return _list()
    if args.remove:
        return _remove(names)
    code = total = 0
    for page in names:
        found = tldr.get(page, args.lang or language())
        if found is None:
            print(t("{page}: no such tldr page (the page of a subcommand is written git-commit)", page=page),
                  file=sys.stderr)
            code = 1
            continue
        recipes, left, elsewhere = found
        others = [r for r in load(hidden=True) if r.source != tldr.folder() / f"{page}.yaml"]
        held = {r.id for r in others}
        # one the person changed keeps its id in their store, and wins there: it is no clash
        clashes = new_problems(others, [*others, *(r for r in recipes if r.id not in held)])
        if clashes:
            raise StoreError(t("nothing imported: ") + "; ".join(clashes))
        _show(recipes)
        if left:
            print(t("{page}: {count} examples left out, the hub cannot hold them as commands", page=page, count=left))
        if elsewhere:
            print(t("{page}: this page sends to {others}", page=page, others=", ".join(elsewhere)))
        if not recipes:
            code = 1
            continue
        total += len(recipes)
        if not args.dry_run:
            tldr.save(page, recipes)
    if total:
        print(t("{count} recipes would be imported", count=total) if args.dry_run
              else t("{count} recipes imported; none is verified here yet", count=total))
        print(t("From tldr-pages, by its contributors, under CC BY 4.0: {url}", url="https://tldr.sh"))
    return code


def register(sub) -> None:
    p = sub.add_parser("tldr", help="make recipes of the tldr pages you name")
    p.add_argument("page", nargs="*", help="a command, or a subcommand as git-commit; none lists the imported pages")
    p.add_argument("--lang", choices=LANGUAGES, help="language of the pages (default: the one of the hub)")
    p.add_argument("--remove", action="store_true", help="remove the recipes of these pages")
    p.add_argument("--dry-run", action="store_true", help="show what would be imported, write nothing")
    p.set_defaults(run=cmd_tldr)
