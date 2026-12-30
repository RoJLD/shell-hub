"""hub output: the commands of the sessions, their exit code, and a search in what they wrote."""

from __future__ import annotations

import argparse
import sys
import time
from contextlib import closing
from datetime import datetime

from ..messages import t
from ..sessions.outputs import DAY, Done, Outputs, keep_days, matching, outputs_file
from ..sessions.private import HIDDEN
from ..store import StoreError
from ._common import one_line


def _when(stamp: float, now: float) -> str:
    then, today = datetime.fromtimestamp(stamp), datetime.fromtimestamp(now)
    return then.strftime("%H:%M" if then.date() == today.date() else "%Y-%m-%d %H:%M")


def _state(done: Done) -> str:
    if done.ended is None:
        return t("cut short") if done.closed else t("running")
    if done.code is None:
        return t("no code")
    return "ok" if done.code == 0 else t("code {code}", code=done.code)


def _command(done: Done) -> str:
    return t("(left out: it may hold a secret)") if done.command == HIDDEN else one_line(done.command)


def _line(done: Done, now: float) -> str:
    who = f"{done.agent:<11} " if done.agent else ""
    return f"{done.id:>5}  {_state(done):<9} {_when(done.started, now):<16} {done.session or '-':<10} {who}{_command(done)}"


def _show(outputs: Outputs, done: Done) -> int:
    lines = outputs.lines(done.id)
    now = time.time()
    print(_line(done, now), file=sys.stderr)
    if done.folder:
        print(t("       in {folder}", folder=done.folder), file=sys.stderr)
    sys.stderr.flush()
    for i, line in enumerate(lines):
        if done.lost and i == done.head:
            print(t("[… {count} lines not kept: the output was too long]", count=done.lost))
        print(t("[left out: it may hold a secret]") if line == HIDDEN else line)
    if not lines:
        print(t("(it wrote nothing)"), file=sys.stderr)
    return 0


def _forget(outputs: Outputs, which: str) -> int:
    if which != "all" and not which.isdecimal():
        raise StoreError(t("--forget takes the number of a command, or all"))
    erased = outputs.forget(None if which == "all" else int(which))
    print(t("{count} commands erased, with their output", count=erased))
    return 0 if erased else 1


def cmd_output(args: argparse.Namespace) -> int:
    days = keep_days()
    path = outputs_file()
    if not path.exists():
        print(t("nothing kept yet: to keep what Claude Code runs, hub agent-log on") if args.agents
              else t("nothing kept yet: only what runs in a session of hub sessions is"), file=sys.stderr)
        return 1
    with closing(Outputs(path)) as outputs:
        if args.forget:
            return _forget(outputs, args.forget)
        outputs.purge(days)
        if args.last or args.show is not None:
            done = outputs.get(None if args.last else args.show, args.agents)
            if not done:
                raise StoreError(t("no command {number} is kept", number=args.show) if args.show is not None
                                 else t("no command is kept"))
            return _show(outputs, done)
        now = time.time()
        words = " ".join(args.words)
        since = None if args.since is None else now - args.since * DAY
        found = outputs.find(words, session=args.session, since=since, failed=args.failed,
                             agents=args.agents, limit=args.top)
        for done in reversed(found):  # the latest at the bottom, next to the prompt
            print(_line(done, now))
            if not words:
                continue
            best, more = matching(outputs.lines(done.id), words)
            for number, line in best:
                print(f"{number:>12}: {_around(line, words)}")
            if more:
                print(t("              and {count} more lines", count=more))
        if not found:
            print(t("nothing matches « {query} »", query=words) if words else t("no command to show"), file=sys.stderr)
            if not args.agents and outputs.find(words, session=args.session, since=since, failed=args.failed,
                                                agents=True, limit=1):
                print(t("but an agent ran some: add --agents"), file=sys.stderr)
            return 1
        print(t("The whole output of one: hub output --show NUMBER"), file=sys.stderr)
    return 0


def _around(line: str, words: str, most: int = 160) -> str:
    """The part of a long line where the first word is."""
    if len(line) <= most:
        return line
    low = line.lower()
    at = min((i for word in words.lower().split() if (i := low.find(word)) >= 0), default=0)
    start = max(0, min(at - most // 3, len(line) - most))
    return ("…" if start else "") + line[start:start + most] + ("…" if start + most < len(line) else "")


def _count(text: str) -> int:
    if not text.isdecimal() or int(text) < 1:
        raise argparse.ArgumentTypeError(t("{text} is not a number above 0", text=text))
    return int(text)


def register(sub) -> None:
    p = sub.add_parser("output", help="find a command of your sessions by what it wrote, with its exit code")
    p.add_argument("words", nargs="*", help="words of the command or of its output; without any, the latest commands")
    p.add_argument("--show", type=_count, metavar="NUMBER", help="print the whole output of this command")
    p.add_argument("--last", action="store_true", help="print the whole output of the last command that ended")
    p.add_argument("--failed", action="store_true", help="only the commands that failed")
    p.add_argument("--agents", action="store_true", help="what agents ran, in place of what you ran")
    p.add_argument("--session", metavar="NAME", help="only this session")
    p.add_argument("--since", type=float, metavar="DAYS", help="only the last DAYS")
    p.add_argument("--top", type=_count, default=20, help="how many commands to show")
    p.add_argument("--forget", metavar="NUMBER", help="erase this command and its output; all erases everything")
    p.set_defaults(run=cmd_output)
