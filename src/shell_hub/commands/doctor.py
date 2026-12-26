"""hub doctor: what this machine and shell give the hub."""

from __future__ import annotations

import argparse
import os
import shutil
import sys

from .. import __version__, translate, usage
from ..store import (
    StoreError,
    load,
    problems,
    store_dir,
)
from ._common import SHELLS, Tty, detect_shell
from .update import installed_with


def cmd_doctor(args: argparse.Namespace) -> int:
    """What this machine and this shell give the hub; nothing is changed."""
    shell = args.shell or detect_shell()
    rows = [("hub", __version__), ("python", f"{sys.version.split()[0]} ({sys.platform})"),
            ("installed with", installed_with()),
            ("shell", f"{shell}" + ("" if args.shell or os.environ.get("HUB_SHELL") else " (detected)")),
            ("MSYSTEM", os.environ.get("MSYSTEM") or "-"),
            ("WSL", os.environ.get("WSL_DISTRO_NAME") or "-")]
    try:
        recipes = load()
        runnable = sum(1 for r in recipes if r.variant_for(shell))
        verified = sum(1 for r in recipes if shell in r.verified)
        rows.append(("store", f"{store_dir()}: {len(recipes)} recipes, {runnable} for {shell}, {verified} verified"))
        found = problems(recipes)
        rows.append(("store check", "ok" if not found else f"{len(found)} problems: run `hub check`"))
    except StoreError as exc:
        rows.append(("store", f"unreadable: {exc}"))
    rows.append(("fzf", shutil.which("fzf") or "not found: the numbered list is used"))
    tty = Tty()
    rows.append(("terminal", "opened directly" if tty._opened else "not opened: stdin and stderr are used"))
    tty.close()
    rows.append(("stdin is a terminal", str(sys.stdin.isatty())))
    try:
        rows.append(("translator", translate.default_translator()))
    except StoreError:
        rows.append(("translator", "none: set HUB_TRANSLATOR"))
    rows.append(("picks recorded", str(len(usage.entries()))))
    for name, value in rows:
        print(f"{name:<20} {value}")
    return 0


def register(sub) -> None:
    p = sub.add_parser("doctor", help="what this machine and shell give the hub; changes nothing")
    p.add_argument("--shell", choices=SHELLS)
    p.set_defaults(run=cmd_doctor)
