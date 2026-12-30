"""hub agent-log: keep what Claude Code runs by itself, to read it with hub output --agents."""

from __future__ import annotations

import argparse
import sys

from .. import agent_log
from ..messages import t
from ..sessions.outputs import outputs_file


def cmd_status(args: argparse.Namespace) -> int:
    if agent_log.is_on():
        print(t("on: the commands of Claude Code are kept; to read them: hub output --agents"))
    else:
        print(t("off: to keep the commands Claude Code runs: hub agent-log on"))
    return 0


def cmd_on(args: argparse.Namespace) -> int:
    outputs_file()  # says so where there are no sessions
    changed = agent_log.turn_on()
    print(t("hook added to {file}", file=agent_log.settings_file()) if changed else t("it was already on"))
    print(t("To read what the agents ran: hub output --agents"))
    return 0


def cmd_off(args: argparse.Namespace) -> int:
    changed = agent_log.turn_off()
    print(t("hook taken out of {file}", file=agent_log.settings_file()) if changed else t("it was already off"))
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    try:
        agent_log.add(sys.stdin.buffer.read().decode("utf-8", "replace"))
    except Exception as exc:
        # Never 2: Claude Code would show it to the agent as an answer to its command.
        print(f"hub: {exc}", file=sys.stderr)
        return 1
    return 0


def register(sub) -> None:
    p = sub.add_parser("agent-log", help="keep the commands Claude Code runs by itself, for hub output --agents (Windows)")
    p.set_defaults(run=cmd_status)
    actions = p.add_subparsers(dest="action")
    q = actions.add_parser("status", help="is it on? (the default)")
    q.set_defaults(run=cmd_status)
    q = actions.add_parser("on", help="add the hook to the settings of Claude Code")
    q.set_defaults(run=cmd_on)
    q = actions.add_parser("off", help="take the hook out; what was kept stays")
    q.set_defaults(run=cmd_off)
    q = actions.add_parser("add", help="what the hook runs: reads one command of Claude Code on its input")
    q.set_defaults(run=cmd_add)
