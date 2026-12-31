"""hub waiting: the commands that wait for the person, from the agents and from the Brain's queue."""

from __future__ import annotations

import argparse
import json
import time
from dataclasses import asdict

from .. import brain_queue, proposals
from ..messages import t
from ..waiting import ago


def _list_as_json() -> int:
    raw, at = brain_queue.read()
    queue = [{**e, "run": made[0] if (made := brain_queue.command_of(e)) else None} for e in raw]
    print(json.dumps({"proposals": [asdict(p) for p in proposals.everything()], "queue": queue, "queue_read": at or None,
                      "queue_error": brain_queue.error() or None}, ensure_ascii=False, indent=1))
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    if args.json:
        return _list_as_json()
    brain_queue.keep_fresh()
    everything = proposals.everything()
    held = [p for p in everything if args.all or p.state == proposals.WAITING]
    states = {proposals.WAITING: "", proposals.PLACED: t("put on your line"), proposals.REFUSED: t("refused")}
    if held:
        print(t("Proposed by agents:"))
    for p in held:
        state = f"  ({states.get(p.state, p.state)})" if p.state != proposals.WAITING else ""
        print(f"  {p.id}  {p.command}{state}\n          {p.by} · « {p.why} » · {p.folder} · "
              + t("{ago} ago", ago=ago(time.time() - p.at)))
    raw, at = brain_queue.read()
    ready = [e for one in raw if (e := brain_queue.entry_of(one))]
    if at:
        print(t("Queue of the Brain, read {ago} ago:", ago=ago(time.time() - at)))
    shown = ready if args.all else ready[:10]
    for e in shown:
        print(f"  {' · '.join(filter(None, (e.who, e.intent, e.reason)))}\n          {e.variants['any']}")
    if len(ready) > len(shown):
        print(t("  … {count} more: hub waiting --all", count=len(ready) - len(shown)))
    if words := len(raw) - len(ready):
        print(t("  {count} more hold no command to run: brain queue --all", count=words))
    if problem := brain_queue.error():
        print(t("The Brain's queue was not read: {problem}", problem=problem))
    elif not at:
        print(t("The Brain's queue has not been read yet: hub waiting refresh"))
    if held or ready:
        print(t("Ctrl+G puts one on your line."))
    elif at:
        print(t("Nothing waits for you."))
    return 0


def cmd_refresh(args: argparse.Namespace) -> int:
    print(t("{count} entries in the Brain's queue", count=brain_queue.refresh()))
    return 0


def cmd_refuse(args: argparse.Namespace) -> int:
    print(t("refused: {command}", command=proposals.settle(args.id, proposals.REFUSED).command))
    return 0


def cmd_back(args: argparse.Namespace) -> int:
    print(t("waiting again: {command}", command=proposals.settle(args.id, proposals.WAITING).command))
    return 0


def register(sub) -> None:
    p = sub.add_parser("waiting", help="the commands that wait for you: proposed by agents, or in the Brain's queue")
    p.add_argument("--all", action="store_true", help="also the proposals already taken or refused, and the whole queue")
    p.add_argument("--json", action="store_true", help="for a dashboard or a script")
    p.set_defaults(run=cmd_list)
    actions = p.add_subparsers(dest="action")
    q = actions.add_parser("refresh", help="read the Brain's queue now")
    q.set_defaults(run=cmd_refresh)
    q = actions.add_parser("refuse", help="take a proposed command away; the agent can read that you refused it")
    q.add_argument("id")
    q.set_defaults(run=cmd_refuse)
    q = actions.add_parser("back", help="put back a proposed command you took or refused")
    q.add_argument("id")
    q.set_defaults(run=cmd_back)
