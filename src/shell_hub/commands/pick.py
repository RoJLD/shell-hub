"""hub pick: choose a recipe and print its command."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess

from .. import picker, usage
from ..choices import choices_for
from ..messages import t
from ..search import rank
from ..store import Recipe, usable
from ._common import SHELLS, Tty, detect_shell, find, load_checked, one_line


def _choose_fzf(ranked: list[Recipe], shell: str, query: str) -> Recipe | None:
    lines = [f"{r.id}\t{r.intent}\t{one_line(r.variant_for(shell)[1])}" for r in ranked]
    try:
        done = subprocess.run(
            ["fzf", "--delimiter", "\t", "--with-nth", "2,3", "--query", query, "--height", "40%",
             "--reverse", "--prompt", "hub> "],
            input="\n".join(lines), stdout=subprocess.PIPE, text=True, encoding="utf-8",
        )
    except OSError:
        return None
    if done.returncode != 0 or not done.stdout.strip():
        return None
    return find(ranked, done.stdout.split("\t", 1)[0].strip())


def _choose_list(ranked: list[Recipe], shell: str, tty: Tty, limit: int = 15) -> Recipe | None:
    shown = ranked[:limit]
    tty.say()  # leave the prompt line, where the search is still typed
    for i, r in enumerate(shown, 1):
        tty.say(f"{i:>3} {picker.label(r, shell)}")
        tty.say(f"     {one_line(r.variant_for(shell)[1])}")
    if len(ranked) > limit:
        tty.say(t("     … {count} more: type more words to narrow", count=len(ranked) - limit))
    answer = tty.ask(t("hub> number (1-{last}), empty to cancel: ", last=len(shown)))
    if not answer or not answer.isdigit() or not 1 <= int(answer) <= len(shown):
        return None
    return shown[int(answer) - 1]


def _nothing(tty: Tty, query: str, shell: str, lacking: list[Recipe]) -> None:
    tty.say(t("hub: nothing matches « {query} » for {shell}", query=query, shell=shell))
    for r in rank(query, lacking, shell)[:3] if query.strip() else []:
        tty.say(t("hub: {id} would match, but {tools} is not installed here", id=r.id,
                  tools=', '.join(r.missing_tools(shell))))


def _ask_param(tty: Tty, recipe: Recipe, name: str, shown: int = 20) -> str | None:
    """Ask for one parameter. "" keeps the default; None cancels the pick."""
    spec = recipe.params.get(name) or {}
    default = spec.get("default")
    hint = f" ({spec['help']})" if spec.get("help") else ""
    shown_default = f" [{default}]" if default is not None else ""
    offered, closed = choices_for(recipe, name)
    for i, value in enumerate(offered[:shown], 1):
        tty.say(f"{i:>3}  {value}")
    if len(offered) > shown:
        tty.say(t("     … {count} more: type the value", count=len(offered) - shown))
    how = ""
    if offered:
        how = t(" number or value") if closed else t(" number, or any value")
    for _ in range(3):
        answer = tty.ask(f"{name}{hint}{shown_default}{how}: ")
        if answer is None:
            return None
        if answer.isdigit() and answer not in offered and 1 <= int(answer) <= min(len(offered), shown):
            return offered[int(answer) - 1]
        if answer and closed and answer not in offered:
            tty.say(t("hub: {name} takes one of: {values}", name=name, values=', '.join(offered)))
            continue
        if answer or default is not None:
            return answer
        tty.say(t("hub: {name} needs a value", name=name))
        return None
    return None


def _ways() -> list[str]:
    """Which pickers to try, in order. HUB_PICKER=fzf, builtin or list forces one; the list always ends it."""
    forced = os.environ.get("HUB_PICKER", "").lower()
    if os.environ.get("HUB_NO_TTY") or forced == "list":
        return ["list"]
    if forced == "builtin":
        return ["builtin", "list"]
    has_fzf = shutil.which("fzf") and not os.environ.get("HUB_NO_FZF")
    if forced == "fzf" and has_fzf:
        return ["fzf"]
    return (["fzf"] if has_fzf else ["builtin"]) + ["list"]


def cmd_pick(args: argparse.Namespace) -> int:
    shell = args.shell or detect_shell()
    # The PowerShell binding passes the line through the environment: Windows PowerShell 5.1 breaks an argument
    # that holds double quotes.
    query = args.query if args.query is not None else os.environ.get("HUB_QUERY", "")
    # Recipes whose program is not installed here are left out; they are named only when nothing else matches.
    recipes, lacking = usable(load_checked(), shell)
    ranked = rank(query, recipes, shell, usage.counts())
    tty = Tty()
    try:
        if not ranked and _ways()[0] != "builtin":
            _nothing(tty, query, shell, lacking)
            return 1
        counts = usage.counts()
        chosen = None
        for way in _ways():
            if way == "fzf":
                # fzf does its own matching: give it every recipe, the best first.
                rest = [r for r in rank("", recipes, shell, counts) if r not in ranked]
                chosen = _choose_fzf(ranked + rest, shell, query)
            elif way == "builtin":
                try:
                    chosen = picker.run(picker.Picker(recipes, shell, counts, query))
                except picker.Unavailable:
                    continue
            elif not ranked:
                _nothing(tty, query, shell, lacking)
                return 1
            else:
                chosen = _choose_list(ranked, shell, tty)
            break
        if chosen is None:
            return 1
        values = {}
        for name in chosen.params_in(shell):
            value = _ask_param(tty, chosen, name)
            if value is None:
                return 1
            if value:
                values[name] = value
        if chosen.danger:
            tty.say(t("hub: this command deletes or overwrites: read it before you press Enter"))
        if not chosen.is_verified(shell):
            tty.say(t("hub: note: nobody has checked this one in {shell} yet. If it works: hub verify {id} --shell "
                      "{shell}", shell=shell, id=chosen.id))
            if chosen.notes:
                tty.say(f"hub: {chosen.notes}")
        print(chosen.render(shell, values))
        usage.record(chosen.id, shell)
        return 0
    finally:
        tty.close()


def register(sub) -> None:
    p = sub.add_parser("pick", help="choose a recipe and print its command (used by the Ctrl+G binding)")
    p.add_argument("--shell", choices=SHELLS)
    p.add_argument("--query", help="what to search (default: $HUB_QUERY)")
    p.set_defaults(run=cmd_pick)
