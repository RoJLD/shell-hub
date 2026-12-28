"""hub translate: ask a model for a spelling, then confirm."""

from __future__ import annotations

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor

from .. import refused, tldr, translate
from ..messages import t
from ..proposal import Review, review
from ..store import (
    Recipe,
    StoreError,
    current_system,
    lookup,
    put,
)
from ._common import SHELLS, Tty, load_checked, one_line

YES = ("y", "yes", "o", "oui")
NO = ("n", "no", "non")
QUIT = ("q", "quit")


def _reviewed(recipe: Recipe, target: str, proposal: str, translator: str) -> Review:
    """Everything wrong with a proposal; the shells read it only when the rest is right."""
    found = translate.check(recipe, target, proposal)
    if proposal.upper() == translate.NONE:
        refused.remember_no_equivalent(recipe.id, target, translator)
    return Review(problems=found) if found else review(proposal, target, recipe.id)


def _confirm(tty: Tty, recipe: Recipe, target: str, proposal: str, seen: Review, more: bool = False) -> str:
    """Show a proposal and act on the answer: "yes", "no", "later" or "quit"."""
    tty.say(f"{recipe.id}: {recipe.intent}")
    for shell, command in recipe.variants.items():
        if command.strip():
            tty.say(f"  [{shell}] {one_line(command)}")
    tty.say(t("  [{target}] proposed:", target=target))
    tty.say(f"      {one_line(proposal)}")
    for note in seen.notes(target):
        tty.say(f"  {note}")
    if seen.effects and not recipe.danger:
        tty.say(t("  the recipe is not marked as dangerous yet: recording this spelling marks it"))
    choices = t("[y]es, [n]o and never again, [Enter] later") + (t(", [q]uit") if more else "")
    answer = tty.ask(t("hub> record this spelling, not verified? {choices}: ", choices=choices))
    if answer is None or (more and answer.lower() in QUIT):
        return "quit"
    if answer.lower() in NO:
        refused.remember(recipe.id, target, proposal)
        return "no"
    if answer.lower() not in YES:
        return "later"
    recipe.variants[target] = proposal
    recipe.verified = [mark for mark in recipe.verified if _spelling(recipe, mark) not in (None, target)]
    recipe.danger = recipe.danger or bool(seen.effects)
    put(recipe)  # a recipe of the seeds or of a team becomes a personal one
    return "yes"


def _spelling(recipe: Recipe, mark: str) -> str | None:
    """The spelling a mark such as bash or bash@macos speaks of."""
    shell, _, system = mark.partition("@")
    found = recipe.variant_for(shell, system)
    return found[0] if found else None


def _lacks(recipe: Recipe, target: str) -> bool:
    """True when nothing is written for this shell; an empty spelling says that there is none on this system."""
    written = (target, f"{target}@{current_system()}")
    return recipe.variant_for(target) is None and not any(key in recipe.variants for key in written)


def _one(args: argparse.Namespace) -> int:
    target = args.to
    recipe = lookup(load_checked(), args.id)
    if target in recipe.variants and not args.replace:
        raise StoreError(t("{id} already has a {target} spelling: pass --replace to propose another", id=recipe.id,
                           target=target))
    if args.retry:
        refused.forget(recipe.id, target)
    translator = args.with_ or translate.default_translator()
    proposal = translate.propose(recipe, target, translator)
    seen = _reviewed(recipe, target, proposal, translator)
    if seen.problems:
        if proposal and proposal.upper() != translate.NONE:
            print(proposal, file=sys.stderr)
        raise StoreError("; ".join(seen.problems))
    if args.dry_run:
        print(proposal)
        for note in seen.notes(target):
            print(f"hub: {note}", file=sys.stderr)
        return 0
    tty = Tty()
    try:
        answer = _confirm(tty, recipe, target, proposal, seen)
    finally:
        tty.close()
    if answer != "yes":
        print(t("nothing recorded: this spelling will not be proposed again") if answer == "no"
              else t("nothing recorded"))
        return 1
    print(t("{id}: {target} spelling recorded; run it, then `hub verify {id} --shell {target}`", id=recipe.id,
            target=target))
    return 0


def _all(args: argparse.Namespace) -> int:
    target = args.to
    translator = args.with_ or translate.default_translator()
    # a tldr page brings many at once: each is asked for by its id
    missing = [r for r in load_checked() if _lacks(r, target) and not tldr.imported(r)]
    if args.retry:
        for r in missing:
            refused.forget(r.id, target)
    asked = [r for r in missing if not refused.no_equivalent(r.id, target, translator)]
    if len(asked) < len(missing):
        print(t("hub: {count} left out: {translator} found no equivalent before (--retry asks again)",
                count=len(missing) - len(asked), translator=translator), file=sys.stderr)
    if not asked:
        print(t("nothing to propose for {target}", target=target))
        return 0
    print(t("hub: asking {translator} for {count} {target} spellings...",
            translator=translator, count=len(asked), target=target), file=sys.stderr, flush=True)

    def propose(recipe: Recipe) -> str | StoreError:
        try:
            out: str | StoreError = translate.propose(recipe, target, translator, quiet=True)
        except StoreError as exc:
            out = exc
        print(f"hub: {recipe.id}: " + (t("failed") if isinstance(out, StoreError) else t("answered")),
              file=sys.stderr, flush=True)
        return out

    # A local model answers one question at a time: a second one would only spend its time waiting.
    pool = ThreadPoolExecutor(1 if "ollama" in translator else 4)
    try:
        answers = list(pool.map(propose, asked))
    finally:
        pool.shutdown(cancel_futures=True)
    if all(isinstance(a, StoreError) for a in answers):
        raise answers[0]

    count = {"yes": 0, "no": 0, "later": 0}
    rejected = 0
    tty = None if args.dry_run else Tty()
    try:
        for recipe, answer in zip(asked, answers):
            if isinstance(answer, StoreError):
                seen = Review(problems=[str(answer)])
            else:
                seen = _reviewed(recipe, target, answer, translator)
            if seen.problems:
                rejected += 1
                print(f"hub: {recipe.id}: {'; '.join(seen.problems)}", file=sys.stderr, flush=True)
            elif tty is None:
                print(f"{recipe.id:<24} {one_line(answer)}")
                if seen.effects:
                    print(f"hub: {recipe.id}: {seen.notes(target)[-1]}", file=sys.stderr, flush=True)
            else:
                tty.say()
                choice = _confirm(tty, recipe, target, answer, seen, more=True)
                if choice == "quit":
                    break
                count[choice] += 1
    finally:
        if tty:
            tty.close()
    if args.dry_run:
        print(t("{count} proposed, {rejected} without a usable proposal", count=len(asked) - rejected,
                rejected=rejected), file=sys.stderr)
        return 0
    print(t("{yes} recorded, {no} refused, {rejected} without a usable proposal, {later} left for later",
            yes=count["yes"], no=count["no"], rejected=rejected,
            later=len(asked) - rejected - count["yes"] - count["no"]))
    if count["yes"]:
        print(t("none is verified: run each one, then `hub verify <id> --shell {target}`", target=target))
    return 0 if count["yes"] else 1


def cmd_translate(args: argparse.Namespace) -> int:
    if bool(args.id) == args.all:
        raise StoreError(t("give one recipe id, or --all"))
    if args.all and args.replace:
        raise StoreError(t("--all only fills in missing spellings: --replace takes one recipe id"))
    return _all(args) if args.all else _one(args)


def register(sub) -> None:
    p = sub.add_parser("translate", help="ask a model for a recipe's spelling in another shell, then confirm")
    p.add_argument("id", nargs="?")
    p.add_argument("--all", action="store_true", help="every recipe with no spelling for this shell")
    p.add_argument("--to", required=True, choices=SHELLS)
    p.add_argument("--with", dest="with_", metavar="TRANSLATOR",
                   help="anthropic, or a command that reads stdin (default: $HUB_TRANSLATOR)")
    p.add_argument("--replace", action="store_true", help="propose again for a shell that has a spelling")
    p.add_argument("--retry", action="store_true", help="forget what was refused before, and ask again")
    p.add_argument("--dry-run", action="store_true", help="print the proposal, record nothing")
    p.set_defaults(run=cmd_translate)
