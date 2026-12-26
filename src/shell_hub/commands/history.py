"""hub history: sort a history file, and turn one of its lines into a recipe."""

from __future__ import annotations

import argparse
import re
import shlex
import sys
import time
from pathlib import Path

from .. import guess, history
from ..secrets import looks_secret
from ..store import (
    ID,
    Recipe,
    StoreError,
    load,
    new_problems,
    put,
    store_file,
)
from ._common import SHELLS, Tty, detect_shell, one_line

_YES = ("y", "yes", "o", "oui")
_NAME = re.compile(r"[a-z_][a-z0-9_]*")


def _known(recipes: list[Recipe]) -> set[str]:
    """Every spelling of the store, as written and with its default values."""
    out = set()
    for r in recipes:
        for key, command in r.variants.items():
            base = key.partition("@")[0]  # bash@macos is bash
            out.add(history.normal(command))
            try:
                out.add(history.normal(r.render("bash" if base == "any" else base)))
            except StoreError:
                pass  # a parameter without a default
    return out


def _ago(seconds: float) -> str:
    days = int(max(0, seconds) // history.DAY)
    return "today" if days == 0 else "1 day ago" if days == 1 else f"{days} days ago"


def _ask_parameters(tty: Tty, command: str, shell: str) -> list[guess.Guess] | None:
    kept: list[guess.Guess] = []
    guesses = guess.parameters(command, shell)
    if guesses:
        tty.say("Parts that may change. Enter keeps the name, another word renames it, - leaves the text as it is.")
    for g in guesses:
        while True:
            answer = tty.ask(f"  {g.value}  [{g.name}]: ")
            if answer is None:
                return None
            name = answer or g.name
            if name == "-":
                break
            if not _NAME.fullmatch(name):
                tty.say("  a name is lowercase letters, digits and _")
            elif any(k.name == name for k in kept):
                tty.say(f"  {name} is already used")
            else:
                g.name = name
                kept.append(g)
                break
    return kept


def _add(tty: Tty, commands: list[history.Seen], shell: str, limit: int, recipes: list[Recipe]) -> int:
    known = _known(recipes)
    commands = [c for c in commands if c.key not in known]
    if not commands:
        tty.say("hub: no line of this history is left to add")
        return 1
    shown = commands[:limit]
    for i, c in enumerate(shown, 1):
        tty.say(f"{i:>3}  {one_line(c.text)}  ({c.count}×)")
    if len(commands) > len(shown):
        tty.say(f"     … {len(commands) - len(shown)} more: hub history --add WORDS narrows")
    answer = tty.ask(f"hub> number (1-{len(shown)}), empty to cancel: ")
    if not answer or not answer.isdecimal() or not 1 <= int(answer) <= len(shown):
        return 1
    command = shown[int(answer) - 1].text
    kept = _ask_parameters(tty, command, shell)
    if kept is None:
        return 1
    text, params = guess.template(command, kept)
    intent = tty.ask("What it does, in a few words: ")
    if not intent:
        tty.say("hub: nothing recorded: a recipe needs its intent")
        return 1
    proposed = guess.slug(intent, {r.id for r in recipes})
    recipe_id = tty.ask(f"id [{proposed}]: ")
    if recipe_id is None:
        return 1
    danger = guess.dangerous(command)
    answer = tty.ask(f"Does it delete or overwrite? [{'Y/n' if danger else 'y/N'}] ")
    if answer is None:
        return 1
    if answer:
        danger = answer.lower() in _YES
    recipe = Recipe(id=recipe_id or proposed, intent=intent, variants={shell: text}, params=params, danger=danger,
                    source=store_file("local"))
    if looks_secret(intent):
        raise StoreError("the intent looks like it holds a secret")
    if not ID.match(recipe.id):
        raise StoreError(f"{recipe.id}: id must be lowercase letters, digits and dashes")
    if any(r.id == recipe.id for r in recipes):
        raise StoreError(f"{recipe.id} already exists: choose another id")
    found = new_problems(recipes, recipes + [recipe])
    if found:
        raise StoreError("; ".join(found))
    tty.say(f"\n{recipe.id}: {recipe.intent}{'  (deletes or overwrites)' if danger else ''}")
    tty.say(f"  [{shell}] {one_line(text)}")
    answer = tty.ask("hub> record this recipe, not verified? [y/N] ")
    if (answer or "").lower() not in _YES:
        tty.say("nothing recorded")
        return 1
    print(f"added {recipe.id} to {put(recipe)}; once seen to work: hub verify {recipe.id} --shell {shell}")
    return 0


def _word(text: str, shell: str) -> str:
    """A path as one word of this shell, with nothing in it read by the shell."""
    if shell in ("bash", "zsh"):
        return shlex.quote(text)
    if shell == "fish":
        return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"
    if shell == "pwsh":
        return "'" + re.sub("(['\u2018-\u201b])", r"\1\1", text) + "'"
    if shell == "nu" and "'" not in text:
        return f"'{text}'"
    if shell == "nu":
        return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return f'"{text}"'


def _zoxide(places: list[history.Seen], shell: str) -> int:
    found, skipped = history.folders(places)
    for folder, score in found:
        print(f"zoxide add --score {score} -- {_word(folder, shell)}")
    print(f"{len(found)} folders, {skipped} left out (relative, or not on this machine). Nothing was run: "
          "paste these lines to teach them to zoxide (0.9.8 or later)", file=sys.stderr)
    return 0 if found else 1


def cmd_history(args: argparse.Namespace) -> int:
    shell = args.shell or detect_shell()
    path = Path(args.file) if args.file else history.history_file(shell)
    if path is None or not path.is_file():
        why = " (cmd keeps none without Clink)" if shell == "cmd" and not args.file else ""
        raise StoreError(f"no history file found for {shell}{why}: pass --file")
    written_by = history.shell_of(path) or shell
    # A file given without --shell may come from any shell: only its content and its name tell.
    hint = args.shell or (None if args.file else shell)
    found = history.sort_history(path, args.recent, shell=hint, since_days=args.since)
    if args.zoxide:
        return _zoxide(found.places, shell)
    if args.add is not None:
        words = [w.lower() for w in args.add]
        least = 1 if words else args.min_count
        matching = [c for c in history.ordered(found.commands, args.sort)
                    if c.count >= least and all(w in c.key.lower() for w in words)]
        tty = Tty()
        try:
            return _add(tty, matching, written_by, args.top, load())
        finally:
            tty.close()
    known = _known(load())
    total = found.read
    now = time.time()

    def age(seen: history.Seen) -> str:
        if seen.at:
            return _ago(now - seen.at)
        back = total - seen.last
        return "just now" if back < 20 else f"{back} lines ago"

    commands = [c for c in history.ordered(found.commands, args.sort) if c.count >= args.min_count]
    print(f"Commands, sorted by {args.sort} (= already a recipe)")
    for c in commands[: args.top]:
        mark = "=" if c.key in known else " "
        print(f"{c.count:>5} {mark} {one_line(c.text)}")
        print(f"        last used {age(c)}")
    if not commands:
        print("      none typed at least", args.min_count, "times")
    places = history.ordered(found.places, args.sort)
    if places:
        moves = sum(p.count for p in places)
        print(f"\nPlaces: {moves} moves to {len(places)} folders. A jump tool serves these better than a recipe: "
              "see hub history --zoxide.")
        for p in places[: args.places]:
            print(f"{p.count:>5}   {p.text}")
            print(f"        last used {age(p)}")
    if found.tools:
        lines = sum(t.count for t in found.tools)
        print(f"\nLeft out: {lines} lines that an editor, an agent or a virtual environment writes by itself.")
        if args.tools:
            for t in history.ordered(found.tools, "count"):
                print(f"{t.count:>5}   {one_line(t.text)}")
    span = f"the last {total} lines" if args.recent else f"{total} lines"
    if args.since is not None:
        span += f" of the last {args.since:g} days"
    print(f"{span} read from {path}, {found.dropped} dropped as possible secrets; nothing was written",
          file=sys.stderr)
    return 0


def register(sub) -> None:
    p = sub.add_parser("history", help="sort a history file: commands worth keeping, places, tool noise")
    p.add_argument("--shell", choices=SHELLS)
    p.add_argument("--file")
    p.add_argument("--add", nargs="*", metavar="WORD",
                   help="choose a line (holding every WORD) and make it a recipe, after you confirm")
    p.add_argument("--zoxide", action="store_true",
                   help="print the lines that teach your frequent folders to zoxide; runs nothing")
    p.add_argument("--top", type=int, default=25, help="how many commands to show")
    p.add_argument("--min-count", type=int, default=2)
    p.add_argument("--sort", choices=("score", "count", "recent"), default="score",
                   help="score: often and still in use (default); count: most often; recent: last used first")
    p.add_argument("--recent", type=int, metavar="LINES", help="read only the last LINES of the file")
    p.add_argument("--since", type=float, metavar="DAYS", help="only the last DAYS, when the shell writes dates")
    p.add_argument("--places", type=int, default=8, help="how many folders to show")
    p.add_argument("--tools", action="store_true", help="show the lines left out as written by tools")
    p.set_defaults(run=cmd_history)
