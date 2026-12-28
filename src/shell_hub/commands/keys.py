"""hub keys: the key of the hub in Windows Terminal and in the terminal of VS Code."""

from __future__ import annotations

import argparse
import json
import shutil
import sys

from ..messages import t
from .wave import START


def windows_terminal() -> dict:
    """An entry for "actions" in Windows Terminal's settings.json.

    Ctrl+G already reaches the shell there. What only the terminal can do is open the picker beside a shell that is
    busy, so this key opens a new tab on it.
    """
    program = "pwsh.exe" if shutil.which("pwsh") else "powershell.exe"
    return {
        "name": t("hub: pick a recipe in a new tab"),
        "keys": "ctrl+shift+g",
        "command": {"action": "newTab", "commandline": f'{program} -NoLogo -NoExit -Command "{START}"'},
    }


def vscode() -> list[dict]:
    """Entries for VS Code's keybindings.json.

    On Windows and Linux VS Code keeps Ctrl+G for its recent folders and sends it to the shell on Ctrl+Alt+G: this
    swaps the two. Ctrl+O already reaches the shell.
    """
    return [
        {"key": "ctrl+g", "command": "workbench.action.terminal.sendSequence", "args": {"text": "\x07"},
         "when": "terminalFocus"},
        {"key": "ctrl+alt+g", "command": "workbench.action.terminal.goToRecentDirectory", "when": "terminalFocus"},
    ]


def cmd_keys(args: argparse.Namespace) -> int:
    if args.terminal == "vscode":
        entries: dict | list[dict] = vscode()
        note = t("Nothing was written. In VS Code, press Ctrl+Shift+P, choose « Preferences: Open Keyboard Shortcuts "
                 "(JSON) »\nand paste this; if the file already holds shortcuts, add only the two entries beside them.")
    else:
        entries = windows_terminal()
        note = t("Nothing was written. In Windows Terminal, press Ctrl+Shift+, to open settings.json\n"
                 "and add this entry to the \"actions\" list. Ctrl+Shift+G then opens the picker in a new tab.")
    print(json.dumps(entries, indent=4, ensure_ascii=False))
    print(note, file=sys.stderr)
    return 0


def register(sub) -> None:
    p = sub.add_parser("keys", help="print the key of the hub for Windows Terminal or VS Code; writes nothing")
    p.add_argument("terminal", choices=["windows-terminal", "vscode"])
    p.set_defaults(run=cmd_keys)
