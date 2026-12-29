"""The shells a session can run, and how each is made to say where it is.

A shell loads the user's own profile, then shell/session.ps1 or session.bash, which reports the folder at each prompt
in a sequence that terminals ignore. The report carries a mark known to this session alone: without it, a file shown
with `cat` could name the folder and the virtual environment the session is started in next time.
"""

from __future__ import annotations

import base64
import binascii
import os
import re
import shutil
import sys
from importlib import resources
from pathlib import Path

from ..errors import StoreError
from ..messages import t

SHELLS = ("pwsh", "powershell", "bash", "wsl")

# A script block, not the file: a policy that refuses script files does not refuse it.
_LOAD = ". ([scriptblock]::Create([IO.File]::ReadAllText($env:HUB_SESSION_SCRIPT)))"
# Without a double quote: wsl.exe splits its command line in its own way. IFS and -f keep a path with spaces whole.
_LOAD_WSL = ("set -f; IFS=; case $SHELL in */bash) exec bash --rcfile $HUB_SESSION_SCRIPT -i;; esac; "
             "exec ${SHELL:-sh} -l")


def program(shell: str) -> str:
    """The program of this shell."""
    if shell == "bash":
        # Not the first bash of the PATH: that one is often WSL's.
        git = shutil.which("git")
        roots = [*Path(git).resolve().parents] if git else []
        for root in (*roots, Path(os.environ.get("ProgramFiles", r"C:\Program Files"), "Git")):
            if (root / "bin" / "bash.exe").is_file() and (root / "usr").is_dir():
                return str(root / "bin" / "bash.exe")
        found = None
    else:
        found = shutil.which(shell)
    if not found:
        raise StoreError(t("{shell} was not found on this computer", shell=shell))
    return found


def script(shell: str) -> str | None:
    """The file this shell loads after the user's own profile."""
    name = {"pwsh": "session.ps1", "powershell": "session.ps1", "bash": "session.bash", "wsl": "session.bash"}.get(shell)
    return str(resources.files("shell_hub").joinpath("shell").joinpath(name)) if name else None


def dressed(shell: str, command: list[str]) -> list[str]:
    """The command line that starts this shell with its script."""
    if shell in ("pwsh", "powershell"):
        return [*command, "-NoLogo", "-NoExit", "-Command", _LOAD]
    if shell == "bash":
        return [*command, "--rcfile", script(shell) or "", "-i"]
    if shell == "wsl":
        return [*command, "-e", "sh", "-c", _LOAD_WSL]
    return command


def marks_overtake() -> bool:
    """Before Windows 11 24H2 the console draws text up to 60 times a second, but passes on at once the sequences it
    does not know: the shell must wait a little, or the end of a command is said before its output."""
    return sys.platform == "win32" and sys.getwindowsversion().build < 26100


def environment(shell: str, mark: str, folder: str, venv: str) -> dict[str, str]:
    """What the script of this shell reads, then removes."""
    path = script(shell)
    if not path:
        return {}
    # The folder too: a profile may go elsewhere, and PowerShell 5.1 does not start in a folder named with [ ].
    found = {"HUB_SESSION_SCRIPT": path, "HUB_SESSION_MARK": mark, "HUB_SESSION_VENV": venv,
             "HUB_SESSION_FOLDER": folder, "HUB_SESSION_PAUSE": os.environ.get("HUB_SESSION_PAUSE") or ("50" if marks_overtake() else "")}
    if shell == "wsl":
        if not folder.startswith("/"):
            found["HUB_SESSION_FOLDER"] = ""  # a folder of Windows: wsl.exe starts there by itself
        passed = "HUB_SESSION_SCRIPT/up:HUB_SESSION_MARK/u:HUB_SESSION_VENV/u:HUB_SESSION_FOLDER/u:HUB_SESSION_PAUSE/u"
        found["WSLENV"] = ":".join(filter(None, (os.environ.get("WSLENV"), passed)))
    return found


class Reports:
    """Reads where the shell is in what it draws."""

    def __init__(self, mark: str) -> None:
        self._start = b"\x1b]7733;" + mark.encode() + b";"
        self._report = re.compile(re.escape(self._start) + rb"([A-Za-z0-9+/=]*);([A-Za-z0-9+/=]*)(?:\x07|\x1b\\)")
        self._tail = b""

    def feed(self, data: bytes) -> tuple[str, str] | None:
        """The last (folder, virtual environment) said, if any."""
        data = self._tail + data
        found = None
        end = 0
        for match in self._report.finditer(data):
            found, end = match, match.end()
        rest = data[end:]
        begun = rest.rfind(self._start)
        if begun >= 0 and len(rest) - begun < 200_000:  # Windows allows a path of 32,767 characters
            self._tail = rest[begun:]
        else:
            self._tail = rest[-(len(self._start) - 1):]
        if not found:
            return None
        try:
            folder, venv = (base64.b64decode(part, validate=True).decode("utf-8") for part in found.groups())
        except (binascii.Error, UnicodeDecodeError):
            return None
        return folder, venv
