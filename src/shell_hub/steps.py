"""The steps of a script as one command, that stops at the first step that fails.

In a recipe file, a script is a spelling written as a list, one command per step:

    variants:
      pwsh:
      - git pull origin {{branch}}
      - npm run build

Its command is placed on the line like any other: the whole of it is there to read before Enter.
"""

from __future__ import annotations

import re

# A step holding one of these is more than one command, or ends the line it is on: it is put between braces.
_POSIX_GROUP = re.compile(r"[;\n#]|\|\||(?<![&>])&(?![&>])")
_FISH_GROUP = re.compile(r"[;\n#]|\|\||&&|(?<![&>])&(?![&>])|\b(?:and|or)\s")
_CMD_GROUP = re.compile(r"\|\||(?<![&>^])&(?![&>])")


def _posix(steps: list[str]) -> str:
    return " &&\n".join(f"{{ {step}\n}}" if _POSIX_GROUP.search(step) else step for step in steps)


def _fish(steps: list[str]) -> str:
    return "\nand ".join(f"begin\n{step}\nend" if _FISH_GROUP.search(step) else step for step in steps)


def _cmd(steps: list[str]) -> str:
    return " && ".join(f"({step})" if _CMD_GROUP.search(step) else step for step in steps)


def _pwsh(steps: list[str]) -> str:
    """Windows PowerShell 5.1 has no `&&`. An `if` that does not run its block sets `$?` back to true, so each step is
    inside the `if` of the one before."""
    # The end of a here-string must start its line: nothing is indented when a step has several lines.
    indent = "" if any("\n" in step for step in steps) else "  "
    lines = []
    for depth, step in enumerate(steps):
        lines.append(indent * depth + step)
        if depth < len(steps) - 1:
            lines.append(indent * depth + "if ($?) {")
    lines += [indent * depth + "}" for depth in reversed(range(len(steps) - 1))]
    return "\n".join(lines)


def join(steps: list[str], shell: str) -> str:
    """One command that runs these steps in order. `shell` is the key of a spelling, such as pwsh or bash@macos."""
    base = shell.partition("@")[0]
    if len(steps) < 2:
        return "".join(steps)
    if base == "nu":  # Nushell stops by itself at a command that fails
        return "\n".join(steps)
    how = {"pwsh": _pwsh, "cmd": _cmd, "fish": _fish}.get(base, _posix)
    return how(steps)
