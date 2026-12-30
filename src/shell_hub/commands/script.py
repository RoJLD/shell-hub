"""hub script: save commands already run as one script, found again in the picker."""

from __future__ import annotations

import argparse
import re
import time
from contextlib import closing
from pathlib import Path

from .. import guess, history, steps
from ..messages import t
from ..secrets import looks_secret
from ..store import StoreError, load
from ._common import SHELLS, Tty, detect_shell, load_checked, one_line
from .add import calls_hub
from .history import _ask_parameters, _positive, record

TAG = "script"
_SESSION_SHELLS = {"pwsh": "pwsh", "powershell": "pwsh", "bash": "bash", "wsl": "bash"}
_BETWEEN = "\n\x1e\n"  # between two steps while their parameters are looked for: blank for the shells' words
_RANGE = re.compile(r"(\d+)(?:-(\d+))?")


def chosen(answer: str, last: int) -> list[int] | None:
    """The numbers of `3 5-7`, in the order given; None when it is not that."""
    out: list[int] = []
    for word in answer.replace(",", " ").split():
        found = _RANGE.fullmatch(word)
        if not found:
            return None
        first, end = int(found[1]), int(found[2] or found[1])
        if not 1 <= first <= end <= last:
            return None
        out += range(first, end + 1)
    return out or None


def _latest(commands: list[str], words: list[str], limit: int) -> list[str]:
    """The last commands that hold these words, each once, at the place it was last run: the latest at the end."""
    kept: dict[str, str] = {}
    for command in commands:
        key = history.normal(command)
        if not key or calls_hub(command) or looks_secret(command) or history.by_a_tool(key):
            continue
        if all(word.lower() in key.lower() for word in words):
            kept.pop(key, None)
            kept[key] = command
    return list(kept.values())[-limit:]


def _from_history(args: argparse.Namespace, shell: str) -> tuple[list[str], str]:
    path = Path(args.history_file) if args.history_file else history.history_file(shell)
    if path is None or not path.is_file():
        raise StoreError(t("no history file found for {shell}: pass --history-file, or --session", shell=shell))
    written_by = args.shell or (history.shell_of(path) if args.history_file else None) or shell
    return [entry.text for entry in history.read_entries(path, written_by)], written_by


def _from_session(args: argparse.Namespace, shell: str) -> tuple[list[str], str]:
    """What the person ran in a session of `hub sessions`, without what failed."""
    from ..sessions.outputs import DAY, Outputs, keep_days, outputs_file
    from ..sessions.places import read_state
    from ..sessions.private import HIDDEN

    path = outputs_file()
    if not path.exists():
        raise StoreError(t("nothing kept yet: only what runs in a session of hub sessions is"))
    with closing(Outputs(path)) as outputs:
        found = outputs.find(session=args.session, since=time.time() - keep_days() * DAY, agents=False, limit=1000)
    state = read_state(args.session)
    if not args.shell and state and state.shell in _SESSION_SHELLS:
        shell = _SESSION_SHELLS[state.shell]
    return [done.command for done in reversed(found) if done.code in (0, None) and done.command != HIDDEN], shell


def _choose(tty: Tty, commands: list[str]) -> list[str] | None:
    for i, command in enumerate(commands, 1):
        tty.say(f"{i:>3}  {one_line(command)}")
    for _ in range(3):
        answer = tty.ask(t("hub> the steps, in order, such as 3 5-7 (empty to cancel): "))
        if not answer:
            return None
        numbers = chosen(answer, len(commands))
        if numbers:
            return [commands[n - 1] for n in numbers]
        tty.say(t("  numbers from 1 to {last}, with - for a range", last=len(commands)))
    return None


def _script(tty: Tty, commands: list[str], shell: str) -> int:
    picked = _choose(tty, commands)
    if picked is None:
        return 1
    whole = _BETWEEN.join(picked)
    # one search over all the steps: a value found in two of them is one parameter
    kept = _ask_parameters(tty, whole, shell)
    if kept is None:
        return 1
    text, params = guess.template(whole, kept)
    parts = text.split(_BETWEEN)
    return record(tty, steps.join(parts, shell), params, shell, load(), steps=parts, tags=[TAG])


def cmd_script(args: argparse.Namespace) -> int:
    shell = args.shell or detect_shell()
    if args.list:
        scripts = [r for r in load_checked() if r.is_script]
        for r in scripts:
            print(f"{r.id:<24} {r.intent}")
            for key, parts in r.steps.items():
                print(f"{'':<25}[{key}] " + " → ".join(one_line(part) for part in parts))
        if not scripts:
            print(t("no script yet: hub script makes one of commands you ran"))
        return 0 if scripts else 1
    commands, shell = _from_session(args, shell) if args.session else _from_history(args, shell)
    commands = _latest(commands, args.words, args.top)
    if not commands:
        raise StoreError(t("no command to make a script of"))
    tty = Tty()
    try:
        return _script(tty, commands, shell)
    finally:
        tty.close()


def register(sub) -> None:
    p = sub.add_parser("script", help="save commands you ran as one script, with parameters, found again in the picker")
    p.add_argument("words", nargs="*", help="only the commands that hold these words")
    p.add_argument("--session", metavar="NAME", help="take what ran without error in this session of hub sessions")
    p.add_argument("--shell", choices=SHELLS, help="the shell the commands were typed in")
    p.add_argument("--history-file", metavar="FILE", help="the history file to read")
    p.add_argument("--top", type=_positive, default=20, metavar="N", help="how many commands to show")
    p.add_argument("--list", action="store_true", help="list the scripts and their steps")
    p.set_defaults(run=cmd_script)
