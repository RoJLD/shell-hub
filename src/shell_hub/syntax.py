"""Read a command with the shell it is for, without running it.

Each shell parses the text and stops there: `bash -n`, `zsh -n`, `fish -N -n`, the parser class of PowerShell,
`nu-check` of Nushell. cmd has no such mode. A shell that is not installed checks nothing, and the caller says so.
"""

from __future__ import annotations

import base64
import os
import re
import shutil
import subprocess
from pathlib import Path

from .messages import t
from .store import PARAM

TIMEOUT = 30

# These make PowerShell's parser load a module while it reads: not worth it for a check.
_PWSH_LOADS = re.compile(r"\b(using|configuration|import-dscresource)\b", re.IGNORECASE)
# The text goes in, and the first error comes out, in base64: Windows PowerShell 5.1 would garble accents.
_PWSH_PARSE = (
    "$t = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($env:HUB_SYNTAX)); "
    "$k = $null; $e = $null; "
    "[void][Management.Automation.Language.Parser]::ParseInput($t, [ref]$k, [ref]$e); "
    "if ($e) { [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($e[0].Message)) }"
)


def _bash() -> str | None:
    if os.name != "nt":
        return shutil.which("bash")
    # The bash.exe of System32 and WindowsApps starts WSL, which may hold no system: take the one of Git.
    git_bash = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Git" / "bin" / "bash.exe"
    if git_bash.is_file():
        return str(git_bash)
    found = shutil.which("bash")
    return None if found and re.search(r"system32|windowsapps", found, re.IGNORECASE) else found


def readers(shell: str) -> list[tuple[str, str]]:
    """The (name, program) able to read this shell's syntax on this machine.

    PowerShell has two: a spelling must suit both Windows PowerShell 5.1 and PowerShell 7.
    """
    names = {"pwsh": ("pwsh", "powershell"), "zsh": ("zsh",), "fish": ("fish",), "nu": ("nu",)}
    if shell in ("bash", "any"):
        program = _bash()
        return [("bash", program)] if program else []
    return [(name, program) for name in names.get(shell, ()) if (program := shutil.which(name))]


def _run(argv: list[str], text: str = "", **variables: str) -> subprocess.CompletedProcess | None:
    env = {k: v for k, v in os.environ.items() if k not in ("BASH_ENV", "ENV")}
    if argv[0].lower().endswith("powershell.exe"):  # started under PowerShell 7, 5.1 would load 7's modules
        env = {k: v for k, v in env.items() if k.upper() != "PSMODULEPATH"}
    env.update(variables)
    try:
        return subprocess.run(argv, input=text.encode("utf-8"), env=env, capture_output=True, timeout=TIMEOUT)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def _error(name: str, program: str, command: str) -> str | None:
    """The first syntax error, "" when the shell reads the command whole, None when it could not say."""
    if name in ("pwsh", "powershell"):
        if _PWSH_LOADS.search(command):
            return None
        encoded = base64.b64encode(command.encode("utf-8")).decode("ascii")
        done = _run([program, "-NoProfile", "-NonInteractive", "-Command", _PWSH_PARSE], HUB_SYNTAX=encoded)
        if done is None or done.returncode != 0:
            return None
        try:
            return base64.b64decode(done.stdout.strip()).decode("utf-8", "replace")
        except ValueError:
            return None
    if name == "nu":
        done = _run([program, "-n", "-c", "$env.HUB_SYNTAX | nu-check --debug"], HUB_SYNTAX=command)
    else:
        flags = {"bash": ["--noprofile", "--norc", "-O", "extglob", "-n"], "zsh": ["-f", "-n"], "fish": ["-N", "-n"]}
        done = _run([program, *flags[name]], command + "\n")
    if done is None:
        return None
    if done.returncode == 0:
        return ""
    lines = [x.strip(" \t×x") for x in done.stderr.decode("utf-8", "replace").splitlines() if x.strip()]
    if name == "nu":
        lines = lines[1:]  # the first one is the name of the error
    return re.sub(r"^(\S*bash(\.exe)?: line \d+: |zsh: |fish: )", "", lines[0]) if lines else t("syntax error")


def check(command: str, shell: str) -> tuple[list[str], list[str]]:
    """(shells that read the command whole, errors of the others); both empty when nothing could be checked."""
    fine, errors = [], []
    for name, program in readers(shell):
        # A parameter has no value yet. A number or a word stands in for it: either may be out of place.
        found = [_error(name, program, PARAM.sub(filler, command)) for filler in ("1", "x")[:1 + bool(PARAM.search(command))]]
        if "" in found:
            fine.append(name)
        elif None not in found:
            errors.append(t("{name} cannot read it: {error}", name=name, error=found[0]))
    return fine, errors
