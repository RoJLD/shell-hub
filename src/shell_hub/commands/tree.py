"""hub tree: the folders in a pane beside the terminal, with what git sees as changed."""

from __future__ import annotations

import argparse
import os
import sys
from importlib import resources

from ..errors import StoreError
from ..messages import t
from ._common import SHELLS, Tty, detect_shell

_KEYS = {"pwsh": "tree.ps1", "bash": "tree.bash", "zsh": "tree.zsh"}


def cmd_tree(args: argparse.Namespace) -> int:
    if args.init:
        script = resources.files("shell_hub").joinpath("shell").joinpath(_KEYS[args.init])
        sys.stdout.write(script.read_text(encoding="utf-8"))
        return 0
    from .. import pane

    if args.pane:
        return pane.run_pane(args.pane)
    folder = args.folder or os.getcwd()
    if not os.path.isdir(folder):
        raise StoreError(t("{folder} is not a folder", folder=folder))
    if args.here or not args.owner:
        return pane.run_here(folder, args.shell or detect_shell())
    try:
        return _key(folder, args)
    except (StoreError, OSError) as exc:
        # Called by the key: PowerShell drops what a key handler writes to stderr, so speak to the terminal itself.
        tty = Tty()
        try:
            tty.say(f"\nhub: {exc}")
        finally:
            tty.close()
        return 2


def _key(folder: str, args: argparse.Namespace) -> int:
    """Ctrl+T: what the pane wants on the line, else close the pane, else open it."""
    from .. import pane, scripts

    scripts.refresh()
    link = pane.link_of(args.owner)
    if wanted := link.take():
        print(wanted[1] if os.environ.get("HUB_QUERY", "").strip() else wanted[0])
    elif link.up():
        link.remove()
    else:
        pane.open_beside(folder, args.shell or detect_shell(), args.owner)
    return 0


def register(sub) -> None:
    p = sub.add_parser("tree", help="the folders as a tree, with what git sees as changed; on Ctrl+T, in a pane beside")
    p.add_argument("folder", nargs="?", metavar="FOLDER", help="where to start (default: this folder)")
    p.add_argument("--here", action="store_true", help="draw it in this terminal, as without the key")
    p.add_argument("--shell", choices=SHELLS)
    p.add_argument("--init", choices=sorted(_KEYS), help="print the script that puts this on Ctrl+T")
    p.add_argument("--owner", type=int, help=argparse.SUPPRESS)  # the shell whose key was pressed
    p.add_argument("--pane", help=argparse.SUPPRESS)
    p.set_defaults(run=cmd_tree)
