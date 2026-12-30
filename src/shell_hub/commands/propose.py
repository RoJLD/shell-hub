"""hub propose: an agent leaves a command for the person, who finds it in Ctrl+G."""

from __future__ import annotations

import argparse
import os

from .. import proposals
from ..messages import t
from ._common import SHELLS, detect_shell


def _their_shell() -> str:
    """The shell of the person, not the one the agent types in: on Windows an agent often uses Git Bash."""
    return "pwsh" if os.name == "nt" and not os.environ.get("HUB_SHELL") else detect_shell()


def cmd_propose(args: argparse.Namespace) -> int:
    by = args.by or ("claude-code" if os.environ.get("CLAUDECODE") else "agent")
    made = proposals.add(args.command_line, args.why, by, args.shell or _their_shell(), args.folder or os.getcwd())
    print(t("proposed ({id}): it waits in Ctrl+G and was not run; what becomes of it: hub waiting --all", id=made.id))
    return 0


def register(sub) -> None:
    p = sub.add_parser("propose", help="leave a command in Ctrl+G for the person to run, with its reason (for agents)")
    p.add_argument("command_line", metavar="COMMAND", help="one line, in the language of the person's shell")
    p.add_argument("--why", required=True, help="the reason, in a few words: the person decides from it")
    p.add_argument("--shell", choices=SHELLS, help="the shell it is written for (default: the person's)")
    p.add_argument("--folder", help="where it must run (default: here)")
    p.add_argument("--by", help="who proposes it (default: the agent, when it says its name)")
    p.set_defaults(run=cmd_propose)
