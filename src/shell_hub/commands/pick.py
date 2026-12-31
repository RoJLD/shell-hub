"""hub pick: choose a recipe and print its command."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys

from .. import brain, clipboard, groups, lastvalues, picker, project, scripts, usage, waiting
from ..choices import choices_for
from ..messages import t
from ..search import rank
from ..store import Recipe, StoreError, usable
from ._common import SHELLS, Tty, detect_shell, find, in_git_bash_window, load_checked, one_line


def _choose_fzf(ranked: list[Recipe], shell: str, query: str, context: str = "") -> tuple[Recipe | None, str]:
    """(the recipe chosen in fzf or None, what was typed in fzf when it closed)."""
    lines = [f"{r.id}\t{r.intent}{picker.origin(r)}\t{one_line(r.variant_for(shell)[1])}" for r in ranked]
    try:
        done = subprocess.run(
            ["fzf", "--delimiter", "\t", "--with-nth", "2,3", "--query", query, "--height", "40%",
             "--reverse", "--prompt", "hub> ", "--print-query",
             *(["--header", context] if context else [])],
            input="\n".join(lines), stdout=subprocess.PIPE, text=True, encoding="utf-8",
        )
    except OSError:
        return None, query
    typed, _, picked = done.stdout.partition("\n")
    if done.returncode != 0 or not picked.strip():
        return None, typed
    return find(ranked, picked.split("\t", 1)[0].strip()), typed


def _choose_list(ranked: list[Recipe], shell: str, tty: Tty, limit: int = 15, context: str = "") -> Recipe | None:
    shown = ranked[:limit]
    tty.say()  # leave the prompt line, where the search is still typed
    if context:
        tty.say(f"  {context}")
    for i, r in enumerate(shown, 1):
        tty.say(f"{i:>3} {picker.label(r, shell)}")
        tty.say(f"     {one_line(r.variant_for(shell)[1])}")
    if len(ranked) > limit:
        tty.say(t("     … {count} more: type more words to narrow", count=len(ranked) - limit))
    answer = tty.ask(t("hub> number (1-{last}), empty to cancel: ", last=len(shown)))
    if not answer or not answer.isdigit() or not 1 <= int(answer) <= len(shown):
        return None
    return shown[int(answer) - 1]


def _note_empty(query: str, shell: str, recipes: list[Recipe], lacking: list[Recipe]) -> None:
    """Remember a search no recipe answers, so that `hub stats` can tell which recipes are missing.

    Not when a recipe exists and only its program is missing here: the recipe is not what lacks.
    """
    if query.strip() and not rank(query, recipes, shell) and not rank(query, lacking, shell):
        usage.record_empty(query, shell)


def _nothing(tty: Tty, query: str, shell: str, lacking: list[Recipe]) -> None:
    _note_empty(query, shell, [], lacking)
    tty.say(t("hub: nothing matches « {query} » for {shell}", query=query, shell=shell))
    for r in rank(query, lacking, shell)[:3] if query.strip() else []:
        tty.say(t("hub: {id} would match, but {tools} is not installed here", id=r.id,
                  tools=', '.join(r.missing_tools(shell))))


def _ask_param(tty: Tty, recipe: Recipe, name: str, shown: int = 20, last: str | None = None) -> str | None:
    """Ask for one parameter. "" keeps the default; None cancels the pick.

    `last` is the value given the last time: it takes the place of the default, so that Enter repeats it.
    """
    spec = recipe.params.get(name) or {}
    default = spec.get("default")
    fixed = recipe.fixed_choices(name)
    if last is not None and (not fixed or last in fixed):
        default = last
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
        if answer:
            return answer
        if default is not None:
            return str(default) if default == last else ""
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
    if in_git_bash_window():
        # fzf is a Windows program: in Git Bash's own window it cannot read single keys and waits for ever.
        has_fzf = False
    return (["fzf"] if has_fzf else ["builtin"]) + ["list"]


def _placed(entry: groups.Entry | None) -> None:
    if entry and entry.on_pick:
        entry.on_pick()


def cmd_pick(args: argparse.Namespace) -> int:
    shell = args.shell or detect_shell()
    # The PowerShell binding passes the line through the environment: Windows PowerShell 5.1 breaks an argument
    # that holds double quotes.
    query = args.query if args.query is not None else os.environ.get("HUB_QUERY", "")
    # Recipes whose program is not installed here are left out; they are named only when nothing else matches.
    recipes, lacking = usable(load_checked(), shell)
    counts = usage.order(recipes)
    ranked = rank(query, recipes, shell, counts)
    above, unread_groups = groups.read(shell, recipes)
    foreign = [e for group in above for e in group.entries if isinstance(e, groups.Entry)]
    entries = rank(query, foreign, shell) if query.strip() else foreign
    waiting.keep_fresh()
    tty = Tty()
    unread = project.notice()
    try:
        if not ranked and not entries and _ways()[0] != "builtin":
            _nothing(tty, query, shell, lacking)
            return 1
        context = brain.line(brain.current())
        chosen = None
        copy = bool(args.copy)
        for way in _ways():
            if way == "fzf":
                # fzf does its own matching: give it every recipe, the best first.
                rest = [r for r in rank("", recipes, shell, counts) if r not in ranked]
                # The entries come last: fzf selects its first line, and Enter by habit must not take one of them.
                others = [e for e in foreign if e not in entries]
                chosen, typed = _choose_fzf(ranked + rest + entries + others, shell, query, context)
                if chosen is None:
                    _note_empty(typed, shell, recipes, lacking)
            elif way == "builtin":
                state = picker.Picker(recipes, shell, counts, query, context=context, groups=above)
                try:
                    chosen = picker.run(state)
                except picker.Unavailable:
                    continue
                if chosen is None:  # the search as it stood when the picker closed, not each key on the way
                    _note_empty(state.query, shell, recipes, lacking)
                copy = copy or state.copy
            elif not ranked and not entries:
                _nothing(tty, query, shell, lacking)
                return 1
            else:
                first = [] if query.strip() else [e for group in above for e in group.entries[:group.shown]]
                listed = first + [r for r in ranked if r not in first] + (entries if query.strip() else [])
                chosen = _choose_list(listed, shell, tty, context=context)
            break
        if chosen is None:
            return 1
        values = {}
        entry = chosen if isinstance(chosen, groups.Entry) else None
        before = {} if entry else lastvalues.last(chosen.id)
        for name in [] if entry and entry.ask else chosen.params_in(shell):
            value = _ask_param(tty, chosen, name, last=before.get(name))
            if value is None:
                return 1
            if value:
                values[name] = value
        if chosen.danger:
            tty.say(t("hub: this command deletes or overwrites: read it before you press Enter"))
        if entry and entry.note:
            tty.say(f"hub: {entry.note}")
        if not entry and not chosen.is_verified(shell):
            tty.say(t("hub: note: nobody has checked this one in {shell} yet. If it works: hub verify {id} --shell "
                      "{shell}", shell=shell, id=chosen.id))
            if chosen.notes:
                tty.say(f"hub: {chosen.notes}")
        try:
            command = entry.ask(tty, shell) if entry and entry.ask else chosen.render(shell, values)
        except StoreError as exc:
            if not entry:
                raise
            tty.say(f"hub: {exc}")
            return 1
        if not command:
            return 1
        if not entry:
            lastvalues.remember(chosen.id, values)
            usage.record(chosen.id, shell)
        if copy:
            if clipboard.copy(command):
                tty.say(t("hub: copied to the clipboard: {command}", command=one_line(command)))
                _placed(entry)
                return 0
            tty.say(t("hub: no program to reach the clipboard here; the command goes on the line instead"))
        # Line ends are written as they are: on Windows a text stream would turn each into CR LF, and the CR
        # would stay inside a command of several lines once a POSIX shell reads it.
        sys.stdout.flush()
        raw = getattr(sys.stdout, "buffer", None)
        if raw is None:
            sys.stdout.write(command + "\n")
        else:
            raw.write((command + "\n").encode("utf-8"))
        sys.stdout.flush()
        _placed(entry)
        return 0
    finally:
        scripts.refresh()
        for said in [*unread_groups, *([unread] if unread else [])]:
            tty.say(said)
        tty.close()


def register(sub) -> None:
    p = sub.add_parser("pick", help="choose a recipe and print its command (used by the Ctrl+G binding)")
    p.add_argument("--shell", choices=SHELLS)
    p.add_argument("--query", help="what to search (default: $HUB_QUERY)")
    p.add_argument("--copy", action="store_true",
                   help="copy the command to the clipboard instead of printing it for the line")
    p.set_defaults(run=cmd_pick)
