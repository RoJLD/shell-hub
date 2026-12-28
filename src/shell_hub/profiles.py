"""Where the Ctrl+G line of each shell goes, and whether it is there.

A profile can load other files, which are not followed: "not found" says where was looked, not that it is missing.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

# shell -> the line that loads the key binding. One entry per shell that has a script in shell/.
LINES = {
    "pwsh": "Invoke-Expression (& hub shell-init pwsh | Out-String)",
    "bash": 'eval "$(hub shell-init bash)"',
    "zsh": 'eval "$(hub shell-init zsh)"',
}
# shell -> the profile as a person names it.
NAMES = {"pwsh": "$PROFILE", "bash": "~/.bashrc", "zsh": "~/.zshrc"}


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
    return []


def _text(path: Path) -> str:
    try:
        data = path.read_bytes()
    except OSError:
        return ""
    # Windows PowerShell 5.1 writes UTF-16 with `>`
    return data.decode("utf-16" if data[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8", "replace")


def loaded_from(shell: str) -> list[Path]:
    """The profiles that hold the line, commented lines left out."""
    line = re.compile(rf"^[^#\n]*\bhub(?:\.exe)?\s+shell-init\s+{shell}\b", re.MULTILINE)
    return [path for path in files(shell) if line.search(_text(path))]
