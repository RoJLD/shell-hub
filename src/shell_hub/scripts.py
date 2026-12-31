"""The key binding scripts, kept as files a profile reads without starting the hub.

Starting the hub each time a terminal opens is slow, above all on Windows. `hub init` writes the scripts in the `shell`
folder of the hub's home. After an upgrade, by whatever tool, the next Ctrl+G or Ctrl+O brings them up to date.
"""

from __future__ import annotations

import contextlib
import os
from importlib import resources
from pathlib import Path

from .home import hub_home

# The scripts a profile can read as a file. Nushell and Clink already keep theirs in a file of their own.
NAMES = ("hub.ps1", "hub.bash", "hub.zsh", "hub.fish", "go.ps1", "go.bash", "go.zsh",
         "tree.ps1", "tree.bash", "tree.zsh")


def folder() -> Path:
    return hub_home() / "shell"


def shipped(name: str) -> bytes:
    """The script as the installed hub has it."""
    return resources.files("shell_hub").joinpath("shell").joinpath(name).read_bytes()


def _write(path: Path, content: bytes) -> None:
    """In one step: a terminal that opens meanwhile reads the old script or the new one, never a half."""
    draft = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    try:
        draft.write_bytes(content)
        os.replace(draft, path)
    finally:
        draft.unlink(missing_ok=True)


def save() -> None:
    """Write every script that is missing or from another version."""
    folder().mkdir(parents=True, exist_ok=True)
    for name in NAMES:
        path, content = folder() / name, shipped(name)
        if not path.is_file() or path.read_bytes() != content:
            _write(path, content)


def refresh() -> None:
    """Bring up to date the scripts that are there. Never in the way: a script of the version before still works."""
    for name in NAMES:
        with contextlib.suppress(OSError):
            path, content = folder() / name, shipped(name)
            if path.is_file() and path.read_bytes() != content:
                _write(path, content)
