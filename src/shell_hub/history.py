"""Read a shell's history file and count the commands typed most often.

Nothing is written. Lines that look like they hold a secret are dropped
before anything is counted or shown.
"""

from __future__ import annotations

import os
import re
from collections import Counter
from dataclasses import dataclass, field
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


# Going somewhere: worth a jump tool or a bookmark, not a recipe.
_PLACE = re.compile(r"^(?:cd|chdir|pushd|sl|set-location)\s+(?:-(?:literal)?path\s+)?(.+)$", re.IGNORECASE)
# Lines that editors, agents and virtual environments write into a terminal, which nobody typed.
_TOOL = (
    re.compile(r"^\$global:LASTEXITCODE\s*=", re.IGNORECASE),
    re.compile(r"^\[Console\]::(?:Output|Input)Encoding\s*=", re.IGNORECASE),
    re.compile(r"^\$OutputEncoding\s*=", re.IGNORECASE),
    re.compile(r"^(?:&|\.|source)\s+\S*activate(?:\.ps1|\.bat|\.fish|\.csh)?[\"']?$", re.IGNORECASE),
    re.compile(r"^(?:conda|mamba)\s+activate\b", re.IGNORECASE),
)


@dataclass
class Seen:
    text: str
    count: int = 0
    last: int = 0  # number of the last line where it was seen, counted from 1
    score: float = 0.0  # each use counts for less the older it is


@dataclass
class Sorted:
    commands: list[Seen] = field(default_factory=list)
    places: list[Seen] = field(default_factory=list)
    tools: list[Seen] = field(default_factory=list)
    read: int = 0
    dropped: int = 0


def _place_key(target: str) -> str:
    target = target.strip().strip("'\"")
    if re.match(r"^[A-Za-z]:[\\/]", target) or "\\" in target:
        target = target.replace("/", "\\").lower()  # Windows paths ignore case
    return target.rstrip("\\/") or target


def _lines(path: Path):
    with path.open(encoding="utf-8", errors="replace") as handle:
        for raw in handle:
            line = _ZSH_EXTENDED.sub("", raw.rstrip("\r\n")).rstrip("`\\").strip()
            if line and not line.startswith("#"):
                yield line


def sort_history(path: Path, recent: int | None = None, half_life: int | None = None) -> Sorted:
    """Sort a history file into commands, places and lines written by tools.

    A history file has no dates in most shells, so age is counted in lines from the end.
    `recent` keeps only the last lines; `half_life` is the age at which a use counts for half.
    """
    lines = list(_lines(path))
    if recent:
        lines = lines[-recent:]
    total = len(lines)
    half = half_life or max(200, total // 4)
    out = Sorted(read=total)
    buckets: dict[str, dict[str, Seen]] = {"commands": {}, "places": {}, "tools": {}}
    for number, line in enumerate(lines, 1):
        if looks_secret(line):
            out.dropped += 1
            continue
        line = " ".join(line.split())
        place = _PLACE.match(line)
        if place:
            text = place.group(1).strip().strip("'\"")
            text = text.rstrip("\\/") if len(text) > 3 else text
            kind, key = "places", _place_key(text)
        elif any(p.search(line) for p in _TOOL):
            kind, key, text = "tools", line, line
        elif len(line) < 8 or " " not in line:
            continue
        else:
            kind, key, text = "commands", line, line
        seen = buckets[kind].setdefault(key, Seen(text))
        seen.count += 1
        seen.last = number
        seen.text = text  # the latest way it was written
        seen.score += 0.5 ** ((total - number) / half)
    out.commands = list(buckets["commands"].values())
    out.places = list(buckets["places"].values())
    out.tools = list(buckets["tools"].values())
    return out


def ordered(seen: list[Seen], by: str = "score") -> list[Seen]:
    keys = {
        "score": lambda s: (-s.score, -s.count, s.text),
        "count": lambda s: (-s.count, -s.last, s.text),
        "recent": lambda s: (-s.last, -s.count, s.text),
    }
    return sorted(seen, key=keys[by])
