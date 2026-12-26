"""hub update: install the latest version, with whatever installed this one."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from importlib import metadata
from pathlib import Path

from .. import __version__
from ..store import StoreError

REPO = "RoJLD/shell-hub"
LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
ON_MAIN = f"https://raw.githubusercontent.com/{REPO}/main/src/shell_hub/__init__.py"
VERSION = re.compile(r"\d+\.\d+\.\d+")


def fetch(url: str) -> str | None:
    """The text at this address, None when there is nothing there."""
    request = urllib.request.Request(url, headers={"User-Agent": "shell-hub"})
    try:
        with urllib.request.urlopen(request, timeout=15) as answer:
            return answer.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise StoreError(f"cannot look for a new version: {url} answered {exc.code}") from exc
    except OSError as exc:
        raise StoreError(f"cannot look for a new version: {exc}") from exc


def latest() -> tuple[str, str]:
    """(version, address to install it from): the last release, or main while there is none."""
    answer = fetch(LATEST)
    if answer is not None:
        tag = str(json.loads(answer).get("tag_name", ""))
        if not re.fullmatch("v" + VERSION.pattern, tag):
            raise StoreError(f"the last release has an unexpected name: {tag!r}")
        wheel = f"shell_hub-{tag[1:]}-py3-none-any.whl"
        return tag[1:], f"https://github.com/{REPO}/releases/download/{tag}/{wheel}"
    found = re.search(rf'__version__ = "({VERSION.pattern})"', fetch(ON_MAIN) or "")
    if not found:
        raise StoreError("cannot look for a new version: no release, and no version on main")
    return found.group(1), f"https://github.com/{REPO}/archive/refs/heads/main.zip"


def _number(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def installed_with() -> str:
    """What holds this copy of the hub: exe, source, pipx, uv, or pip."""
    if getattr(sys, "frozen", False):
        return "exe"
    try:
        origin = metadata.distribution("shell-hub").read_text("direct_url.json")
    except metadata.PackageNotFoundError:
        return "source"
    if origin and json.loads(origin).get("dir_info", {}).get("editable"):
        return "source"
    if (Path(sys.prefix) / "pipx_metadata.json").is_file():
        return "pipx"
    if (Path(sys.prefix) / "uv-receipt.toml").is_file():
        return "uv"
    return "pip"


def install_command(how: str, source: str) -> list[str]:
    """The command that installs `source` over this copy."""
    if how in ("pipx", "uv"):
        # Both rebuild the environment, so the optional SDK has to be asked for again.
        extra = "[anthropic]" if importlib.util.find_spec("anthropic") else ""
        wanted = f"shell-hub{extra} @ {source}"
        return ["pipx", "install", "--force", wanted] if how == "pipx" else ["uv", "tool", "install", "--force", wanted]
    if importlib.util.find_spec("pip"):
        return [sys.executable, "-m", "pip", "install", "--upgrade", source]
    if shutil.which("uv"):
        return ["uv", "pip", "install", "--python", sys.executable, "--upgrade", source]
    raise StoreError(f"neither pip nor uv is there to install {source}")


def windows() -> bool:
    return os.name == "nt"


def written(command: list[str]) -> str:
    """The command as a line to paste."""
    return subprocess.list2cmdline(command) if windows() else shlex.join(command)


def in_a_window(command: list[str]) -> None:
    """Run the command in a console of its own, once this program is over.

    Windows does not let anyone replace hub.exe while it runs, so it cannot wait for its own update.
    """
    line = written(command).replace("%", "%%")
    script = Path(tempfile.mkdtemp(prefix="hub-update-")) / "update.cmd"
    script.write_text("\r\n".join([
        "@echo off", "chcp 65001 >nul", "title hub update", "echo Waiting for hub to end...",
        "ping -n 3 127.0.0.1 >nul", line,
        "if errorlevel 1 (echo The update failed: the lines above say why.) else (",
        "echo Done. hub init --refresh brings the corrected seed recipes.)",
        "if not defined HUB_NO_TTY pause", '(goto) 2>nul & rd /s /q "%~dp0"', ""]), encoding="utf-8", newline="")
    try:
        subprocess.Popen(["cmd", "/d", "/c", str(script)], cwd=Path.home(),
                         creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
    except OSError as exc:
        raise StoreError(f"cannot open a window for the update ({exc}); paste this line:\n{written(command)}") from exc


def cmd_update(args: argparse.Namespace) -> int:
    how = installed_with()
    if args.source:
        path = Path(args.source)
        version, source = None, path.resolve().as_uri() if path.exists() else args.source
    else:
        version, source = latest()
        if _number(version) <= _number(__version__):
            print(f"hub {__version__} is up to date")
            return 0
        print(f"hub {__version__} is installed, {version} is available")
    if how == "source":
        raise StoreError("this copy runs from a working folder: update it with git pull")
    if how == "exe":
        print("This copy is the Windows program. If scoop installed it: scoop update shell-hub\n"
              f"Otherwise take the new one at https://github.com/{REPO}/releases/latest")
        return 0
    command = install_command(how, source)
    if args.check:
        print(f"to install it: {written(command)}")
        return 0
    if windows():
        in_a_window(command)
        print(f"The update goes on in a new window. If none opens, paste this line:\n{written(command)}")
        return 0
    print(written(command), flush=True)
    try:
        code = subprocess.run(command).returncode
    except OSError as exc:
        raise StoreError(f"{command[0]} did not start: {exc}") from exc
    if code:
        raise StoreError(f"the update failed (exit code {code}); hub {__version__} was installed before it")
    print(f"hub {version} is installed." if version else f"{args.source} is installed.",
          "`hub init --refresh` brings the corrected seed recipes.")
    return 0


def register(sub) -> None:
    p = sub.add_parser("update", help="install the latest version of hub")
    p.add_argument("--check", action="store_true", help="only say whether there is one, and how to install it")
    p.add_argument("--from", dest="source", metavar="FILE_OR_URL", help="install this package instead of the latest")
    p.set_defaults(run=cmd_update)
