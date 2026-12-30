"""Where the Ctrl+G line of each shell goes, and whether it is there.

A profile can load other files, which are not followed: "not found" says where was looked, not that it is missing.
"""

from __future__ import annotations

import os
import re
import shlex
import shutil
import sys
from pathlib import Path

from . import scripts

# shell -> the line that loads the key binding. One entry per shell that has a script in shell/.
LINES = {
    "pwsh": '. "$HOME/.hub/shell/hub.ps1"',
    "bash": ". ~/.hub/shell/hub.bash",
    "zsh": ". ~/.hub/shell/hub.zsh",
    "fish": "source ~/.hub/shell/hub.fish",
    "nu": "source ($nu.default-config-dir | path join hub.nu)",
    "cmd": 'hub shell-init clink > "%LOCALAPPDATA%\\clink\\hub.lua"',
}
# The script of the shells whose profile reads it in the hub's home, where `hub init` writes it (see scripts.py).
KEPT = {"pwsh": "hub.ps1", "bash": "hub.bash", "zsh": "hub.zsh", "fish": "hub.fish"}
# What to run once before that line works. For cmd, the line itself is run once: Clink loads what is in its folder.
FIRST = {"nu": "hub shell-init nu | save -f ($nu.default-config-dir | path join hub.nu)"}
# shell -> the programs that say it is here. cmd has no key binding of its own: Clink gives it one.
PROGRAMS = {"pwsh": ("pwsh", "powershell"), "cmd": ("clink",)}
# shell -> the profile as a person names it.
NAMES = {"pwsh": "$PROFILE", "bash": "~/.bashrc", "zsh": "~/.zshrc", "fish": "~/.config/fish/config.fish",
         "nu": "config.nu", "cmd": "Clink"}


def _documents() -> Path:
    """The Documents folder of Windows, which OneDrive often moves."""
    if sys.platform == "win32":
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
                return Path(os.path.expandvars(str(winreg.QueryValueEx(key, "Personal")[0])))
        except OSError:
            pass
    return Path.home() / "Documents"


def files(shell: str) -> list[Path]:
    """The profiles this shell reads when a person opens it, whether they exist or not."""
    home = Path.home()
    if shell == "bash":
        return [home / name for name in (".bashrc", ".bash_profile", ".profile")]
    if shell == "zsh":
        return [Path(os.environ.get("ZDOTDIR") or home) / ".zshrc"]
    if shell == "pwsh":
        if os.name == "nt":
            folders = [_documents() / "PowerShell", _documents() / "WindowsPowerShell"]
        else:
            folders = [Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config") / "powershell"]
        return [folder / name for folder in folders for name in ("Microsoft.PowerShell_profile.ps1", "profile.ps1")]
    if shell == "fish":
        return [Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config") / "fish" / "config.fish"]
    if shell == "nu":
        folder = os.environ.get("XDG_CONFIG_HOME") or (
            os.environ.get("APPDATA") if os.name == "nt"
            else home / "Library" / "Application Support" if sys.platform == "darwin" else None)
        return [Path(folder or home / ".config") / "nushell" / "config.nu"]
    if shell == "cmd" and os.environ.get("LOCALAPPDATA"):
        return [Path(os.environ["LOCALAPPDATA"]) / "clink" / "hub.lua"]
    return []


def here(shell: str) -> bool:
    return any(shutil.which(program) for program in PROGRAMS.get(shell, (shell,)))


def _text(path: Path) -> str:
    try:
        data = path.read_bytes()
    except OSError:
        return ""
    # Windows PowerShell 5.1 writes UTF-16 with `>`
    return data.decode("utf-16" if data[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8", "replace")


def line(shell: str) -> str:
    """The line to add to the profile. It names the hub's home in full when $HUB_HOME moves it."""
    if shell not in KEPT or not os.environ.get("HUB_HOME"):
        return LINES[shell]
    path = (scripts.folder().absolute() / KEPT[shell]).as_posix()  # PowerShell takes / as well, Git Bash only that
    if shell == "pwsh":
        return ". '" + path.replace("'", "''") + "'"
    return f"{'source' if shell == 'fish' else '.'} {shlex.quote(path)}"


def _started(shell: str) -> str:
    """The line that starts the hub to get the script, as the profiles written for hub 0.9 and older do."""
    return rf"\bhub(?:\.exe)?\s+shell-init\s+{shell}\b"


def _holding(shell: str, wanted: str) -> list[Path]:
    """The profiles that hold this, commented lines left out."""
    found = re.compile(rf"^[^#\n]*(?:{wanted})", re.MULTILINE)
    return [path for path in files(shell) if found.search(_text(path))]


def slow(shell: str) -> list[Path]:
    """The profiles that start the hub each time a terminal opens, though the script is kept in a file."""
    return _holding(shell, _started(shell)) if shell in KEPT else []


def loaded_from(shell: str) -> list[Path]:
    """The profiles that hold the line, commented lines left out."""
    wanted = {"nu": r"\bsource\b.*\bhub\.nu\b", "cmd": r"\bhub_pick\b"}.get(shell)
    return _holding(shell, wanted or rf"{_started(shell)}|[\\/]shell[\\/]{re.escape(KEPT[shell])}")
