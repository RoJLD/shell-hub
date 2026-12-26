"""hub shell-init: print a key binding script."""

from __future__ import annotations

import argparse
import sys
from importlib import resources


def cmd_shell_init(args: argparse.Namespace) -> int:
    name = {"pwsh": "hub.ps1", "bash": "hub.bash", "zsh": "hub.zsh"}[args.shell]
    sys.stdout.write(resources.files("shell_hub").joinpath("shell", name).read_text(encoding="utf-8"))
    return 0


def register(sub) -> None:
    p = sub.add_parser("shell-init", help="print the key binding script of a shell")
    p.add_argument("shell", choices=["pwsh", "bash", "zsh"])
    p.set_defaults(run=cmd_shell_init)
