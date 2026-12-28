"""hub shell-init: print a key binding script."""

from __future__ import annotations

import argparse
import sys
from importlib import resources

# What `hub shell-init` knows. `clink` is cmd.exe with Clink: plain cmd.exe has no key bindings.
SCRIPTS = {"pwsh": "hub.ps1", "bash": "hub.bash", "zsh": "hub.zsh", "fish": "hub.fish", "nu": "hub.nu",
           "clink": "hub.lua"}


def cmd_shell_init(args: argparse.Namespace) -> int:
    name = SCRIPTS[args.shell]
    sys.stdout.write(resources.files("shell_hub").joinpath("shell", name).read_text(encoding="utf-8"))
    return 0


def register(sub) -> None:
    p = sub.add_parser("shell-init", help="print the key binding script of a shell")
    p.add_argument("shell", choices=sorted(SCRIPTS))
    p.set_defaults(run=cmd_shell_init)
