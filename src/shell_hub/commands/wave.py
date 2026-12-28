"""hub wave: a button of Wave Terminal that opens a terminal on the picker."""

from __future__ import annotations

import argparse
import json
import sys
from importlib import resources

from ..messages import t

START = "Invoke-Expression (& hub wave --start pwsh | Out-String)"


def widget() -> dict:
    """The entry for Wave's widgets.json. Wave runs the init script once the PowerShell profile is loaded."""
    return {"hub": {
        "icon": "terminal",
        "label": "hub",
        "description": t("Pick a recipe in a new terminal"),
        "blockdef": {"meta": {"view": "term", "controller": "shell", "cmd:initscript.pwsh": START}},
    }}


def cmd_wave(args: argparse.Namespace) -> int:
    if args.start:
        sys.stdout.write(resources.files("shell_hub").joinpath("shell").joinpath("wave.ps1").read_text(encoding="utf-8"))
        return 0
    print(json.dumps(widget(), indent=4, ensure_ascii=False))
    print(t("Nothing was written. In a Wave terminal, open the file with: wsh editconfig widgets.json\n"
            "then paste this in it; if it already holds widgets, add only the \"hub\" entry beside them."),
          file=sys.stderr)
    return 0


def register(sub) -> None:
    p = sub.add_parser("wave", help="print the Wave Terminal button that opens the picker; writes nothing")
    p.add_argument("--start", choices=["pwsh"], help="print the script this button runs in the new terminal")
    p.set_defaults(run=cmd_wave)
