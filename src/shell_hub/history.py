"""Read a shell's history file and count the commands typed most often.

Nothing is written. Lines that look like they hold a secret are dropped
before anything is counted or shown.
"""

from __future__ import annotations

import os
import re
from collections import Counter
from pathlib import Path

from .secrets import looks_secret

_ZSH_EXTENDED = re.compile(r"^: \d+:\d+;")


def history_file(shell: str) -> Path | None:
    """The usual history file of a shell on this machine, or None."""
    home = Path.home()
    if shell == "pwsh":
        candidates = []
        appdata = os.environ.get("APPDATA")
        if appdata:
            candidates.append(
                Path(appdata) / "Microsoft" / "Windows" / "PowerShell" / "PSReadLine" / "ConsoleHost_history.txt"
            )
        candidates.append(home / ".local" / "share" / "powershell" / "PSReadLine" / "ConsoleHost_history.txt")
    elif shell == "bash":
        candidates = [Path(os.environ.get("HISTFILE") or home / ".bash_history")]
    elif shell == "zsh":
        candidates = [Path(os.environ.get("HISTFILE") or home / ".zsh_history")]
    else:
        return None
    for path in candidates:
        if path.is_file():
            return path
    return None


def top_commands(path: Path, limit: int = 40, min_count: int = 2) -> tuple[list[tuple[int, str]], int, int]:
    """(count, command) most typed first, lines read, lines dropped as secrets."""
    counts: Counter[str] = Counter()
    read = dropped = 0
    with path.open(encoding="utf-8", errors="replace") as handle:
        for raw in handle:
            line = _ZSH_EXTENDED.sub("", raw.rstrip("\r\n")).rstrip("`\\").strip()
            if not line or line.startswith("#"):
                continue
            read += 1
            if looks_secret(line):
                dropped += 1
                continue
            line = " ".join(line.split())
            if len(line) < 8 or " " not in line:
                continue
            counts[line] += 1
    top = [(n, cmd) for cmd, n in counts.most_common() if n >= min_count][:limit]
    return top, read, dropped
