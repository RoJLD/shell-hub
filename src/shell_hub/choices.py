"""The values a parameter can take: a fixed list, or the lines a command prints.

    params:
      level: {choices: [debug, info, error], default: info}
      branch: {choices_from: "git branch --format=%(refname:short)"}

`choices` is closed: rendering refuses any other value. `choices_from` is a help: any value can still be typed.

`choices_from` is the only command the hub runs by itself, so it is kept narrow. It is started as a program with its
arguments, never through a shell (no pipe, no `;`, no variable), which also makes one spelling enough for every shell.
The one of a recipe from a team or a project is not started, since someone else can change it at any pull, unless $HUB_TEAM_COMMANDS is 1.
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from pathlib import Path

from .store import PROJECT, Recipe

TIMEOUT = 5
LIMIT = 500


def _program(name: str) -> str | None:
    found = shutil.which(name)
    if found and os.name == "nt" and not os.path.dirname(name):
        # Windows looks in the current folder first: a git.exe lying in a downloaded folder must not be started.
        if Path(found).resolve().parent == Path.cwd().resolve():
            return None
    return found


def from_command(command: str) -> list[str]:
    """The lines this command prints, once each; empty when it cannot run, fails or takes too long."""
    try:
        argv = shlex.split(command)
        program = _program(argv[0]) if argv else None
        if program is None:
            return []
        done = subprocess.run([program, *argv[1:]], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, timeout=TIMEOUT)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []
    if done.returncode != 0:
        return []
    lines = (line.strip() for line in done.stdout.decode("utf-8", "replace").splitlines())
    return list(dict.fromkeys(line for line in lines if line and line.isprintable()))[:LIMIT]


def choices_for(recipe: Recipe, name: str) -> tuple[list[str], bool]:
    """(values to offer for this parameter, True when no other value is accepted)."""
    fixed = recipe.fixed_choices(name)
    if fixed:
        return fixed, True
    command = (recipe.params.get(name) or {}).get("choices_from")
    if recipe.store.startswith(("team:", PROJECT)) and os.environ.get("HUB_TEAM_COMMANDS") != "1":
        return [], False
    return (from_command(str(command)) if command else []), False
