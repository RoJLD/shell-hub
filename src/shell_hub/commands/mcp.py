"""hub mcp: the MCP server that lets an agent work in the sessions, in the user's sight."""

from __future__ import annotations

import argparse
import sys

from ..messages import t
from ..store import StoreError


def cmd_mcp(args: argparse.Namespace) -> int:
    if sys.platform != "win32":
        raise StoreError(t("hub mcp is for the sessions of Windows; on Linux and macOS, an agent can use tmux"))
    if args.window:
        from ..sessions.start import open_window

        open_window(args.window)
        return 0
    from ..mcp import serve

    if sys.stdin.isatty():
        raise StoreError(t("an agent starts this, not you; for Claude Code: {command}",
                           command="claude mcp add --scope user hub -- hub mcp"))
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr, unused-ignore]
    serve()
    return 0


def register(sub) -> None:
    p = sub.add_parser("mcp", help="let an agent work in sessions you watch (MCP server, Windows)")
    p.add_argument("--window", nargs=argparse.REMAINDER, help=argparse.SUPPRESS)
    p.set_defaults(run=cmd_mcp)
