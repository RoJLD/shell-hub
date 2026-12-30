"""Read a shell's history file and count the commands typed most often.

Nothing is written. Lines that look like they hold a secret are dropped
before anything is counted or shown.

Formats read: bash (with or without `#seconds` lines), zsh (plain or `: seconds:duration;command`), PowerShell,
fish, Nushell (text or SQLite) and cmd through Clink. The content decides first, then the name of the file.
"""

from __future__ import annotations

import os
import re
import sqlite3
import sys
import time
from collections import Counter
from collections.abc import Iterator
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path

from .messages import t
from .secrets import looks_secret
from .store import StoreError

_ZSH_EXTENDED = re.compile(r"^: (\d+):\d+;")
_BASH_TIME = re.compile(r"^#(\d{9,11})$")
_CLINK_TIME = re.compile(r"^\|\s*time=(\d+)")
_SQLITE = b"SQLite format 3\x00"
DAY = 86400
HALF_LIFE_DAYS = 30


@dataclass
class Entry:
    """One command as typed, and when (seconds since 1970) if the shell wrote it."""

    text: str
    at: int | None = None


def _nu_dir(home: Path) -> Path:
    if os.environ.get("XDG_CONFIG_HOME"):
        return Path(os.environ["XDG_CONFIG_HOME"]) / "nushell"
    if os.environ.get("APPDATA"):
        return Path(os.environ["APPDATA"]) / "nushell"
    if sys.platform == "darwin":
        return home / "Library" / "Application Support" / "nushell"
    return home / ".config" / "nushell"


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
    elif shell == "fish":
        candidates = [Path(os.environ.get("XDG_DATA_HOME") or home / ".local" / "share") / "fish" / "fish_history"]
    elif shell == "nu":
        found = [p for p in (_nu_dir(home) / "history.sqlite3", _nu_dir(home) / "history.txt") if p.is_file()]
        candidates = sorted(found, key=lambda p: p.stat().st_mtime, reverse=True)  # the one in use
    elif shell == "cmd":  # cmd itself keeps no history: Clink does
        folders = [os.environ.get("CLINK_PROFILE")]
        if os.environ.get("LOCALAPPDATA"):
            folders.append(os.path.join(os.environ["LOCALAPPDATA"], "clink"))
        candidates = [Path(folder) / "clink_history" for folder in folders if folder]
    else:
        return None
    for path in candidates:
        if path.is_file():
            return path
    return None


def shell_of(path: Path) -> str | None:
    """The shell that wrote this history file, or None when nothing in it tells."""
    with path.open("rb") as handle:
        head = handle.read(4096)
    name = path.name.lower()
    if head.startswith(_SQLITE):
        return "nu"
    if head.lstrip().startswith(b"- cmd: ") or name == "fish_history":
        return "fish"
    if "zsh" in name or re.match(rb": \d+:\d+;", head):
        return "zsh"
    if name.startswith("clink_history"):
        return "cmd"
    if name == "consolehost_history.txt":
        return "pwsh"
    if path.parent.name.lower() == "nushell":
        return "nu"
    if "bash" in name:
        return "bash"
    return None


def _unmeta(data: bytes) -> bytes:
    """zsh writes some bytes, among them those of accents, as 0x83 then the byte with one bit turned."""
    return re.sub(rb"\x83(.)", lambda m: bytes([m.group(1)[0] ^ 0x20]), data, flags=re.DOTALL)


def _fish(text: str) -> Iterator[Entry]:
    entry = None
    for line in text.split("\n"):
        if line.startswith("- cmd: "):
            if entry:
                yield entry
            command = re.sub(r"\\([\\n])", lambda m: "\n" if m.group(1) == "n" else "\\", line[7:].rstrip("\r"))
            entry = Entry(command)
        elif entry and re.fullmatch(r"  when: \d+\s*", line):
            entry.at = int(line.split(":")[1])
    if entry:
        yield entry


def _nu_sqlite(path: Path) -> Iterator[Entry]:
    uri = path.resolve().as_uri() + "?mode=ro"
    try:
        with closing(sqlite3.connect(uri, uri=True)) as db:
            rows = db.execute("select command_line, start_timestamp from history order by id").fetchall()
    except sqlite3.Error as exc:
        raise StoreError(t("{path}: not a Nushell history that can be read ({exc})", path=path, exc=exc)) from exc
    for command, stamp in rows:
        if command:
            yield Entry(str(command), stamp // 1000 if stamp else None)


def _text_lines(text: str, shell: str | None) -> Iterator[Entry]:
    # PowerShell ends a line that goes on with a backtick, zsh with a backslash. Elsewhere the mark is only dropped.
    goes_on = {"zsh": "\\", "pwsh": "`", None: "`"}.get(shell)
    at = None
    parts: list[str] = []
    for raw in text.split("\n"):
        line = raw.rstrip("\r")
        if not parts:
            stamp = _BASH_TIME.match(line) or (_CLINK_TIME.match(line) if shell == "cmd" else None)
            if stamp:
                at = int(stamp.group(1))
                continue
            if shell == "cmd" and line.startswith("|"):  # Clink: its own marks and the lines it deleted
                continue
            stamp = _ZSH_EXTENDED.match(line)
            if stamp:
                at, line = int(stamp.group(1)), line[stamp.end():]
        if goes_on and line.endswith(goes_on):
            parts.append(line[:-1])
            continue
        yield Entry("\n".join(parts + [line]), at)
        parts = []
        if shell in ("cmd", "zsh"):  # one date per command; in bash the lines of one command share it
            at = None
    if parts:
        yield Entry("\n".join(parts), at)


def read_entries(path: Path, shell: str | None = None) -> list[Entry]:
    """Every command of a history file, oldest first, without blank lines and comments."""
    shell = shell_of(path) or shell
    with path.open("rb") as handle:
        sqlite = handle.read(len(_SQLITE)) == _SQLITE
    if sqlite:
        found = _nu_sqlite(path)
    else:
        data = path.read_bytes()
        text = (_unmeta(data) if shell == "zsh" else data).decode("utf-8-sig", errors="replace")
        if shell == "fish":
            found = _fish(text)
        else:
            if shell == "nu":
                # One command a line: the line breaks inside it are written <\n>.
                found = (Entry(line.rstrip("\r").replace("<\\n>", "\n")) for line in text.split("\n"))
            else:
                found = _text_lines(text, shell)
    out = []
    for entry in found:
        entry.text = entry.text.strip()
        if shell not in ("nu", "fish"):
            entry.text = entry.text.rstrip("`\\").rstrip()
        if entry.text and not entry.text.startswith("#"):
            out.append(entry)
    return out


def normal(command: str) -> str:
    """The command with its spaces evened out, to tell that two lines are the same one."""
    lines = (" ".join(line.split()) for line in command.splitlines())
    return "\n".join(line for line in lines if line)


def top_commands(path: Path, limit: int = 40, min_count: int = 2) -> tuple[list[tuple[int, str]], int, int]:
    """(count, command) most typed first, lines read, lines dropped as secrets."""
    counts: Counter[str] = Counter()
    read = dropped = 0
    for entry in read_entries(path):
        read += 1
        if looks_secret(entry.text):
            dropped += 1
            continue
        line = normal(entry.text)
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


def by_a_tool(line: str) -> bool:
    """A line nobody typed."""
    return any(p.search(line) for p in _TOOL)


@dataclass
class Seen:
    text: str
    count: int = 0
    last: int = 0  # number of the last line where it was seen, counted from 1
    score: float = 0.0  # each use counts for less the older it is
    at: int | None = None  # when it was last used, if the shell wrote it
    key: str = ""  # what tells two lines apart


@dataclass
class Sorted:
    commands: list[Seen] = field(default_factory=list)
    places: list[Seen] = field(default_factory=list)
    tools: list[Seen] = field(default_factory=list)
    read: int = 0
    dropped: int = 0
    dated: int = 0  # how many of the lines read have a date


def _place_key(target: str) -> str:
    target = target.strip().strip("'\"")
    if re.match(r"^[A-Za-z]:[\\/]", target) or "\\" in target:
        target = target.replace("/", "\\").lower()  # Windows paths ignore case
    return target.rstrip("\\/") or target


def sort_history(path: Path, recent: int | None = None, half_life: int | None = None, shell: str | None = None,
                 since_days: float | None = None) -> Sorted:
    """Sort a history file into commands, places and lines written by tools.

    Age is counted in days when most lines have a date (a use counts for half after 30 days), else in lines from
    the end (`half_life` is the age at which a use counts for half).
    `recent` keeps only the last lines, `since_days` only the lines dated within that many days.
    """
    entries = read_entries(path, shell)
    if since_days is not None:
        if entries and not any(e.at for e in entries):
            raise StoreError(t("{path} has no dates: use --recent LINES instead", path=path))
        start = time.time() - since_days * DAY
        entries = [e for e in entries if e.at and e.at >= start]
    if recent:
        entries = entries[-recent:]
    total = len(entries)
    half = half_life or max(200, total // 4)
    stamps = [e.at for e in entries if e.at]
    by_date = half_life is None and bool(stamps) and 2 * len(stamps) >= total
    oldest, newest = (min(stamps), max(stamps)) if stamps else (0, 0)
    out = Sorted(read=total, dated=len(stamps))
    buckets: dict[str, dict[str, Seen]] = {"commands": {}, "places": {}, "tools": {}}
    for number, entry in enumerate(entries, 1):
        if looks_secret(entry.text):
            out.dropped += 1
            continue
        line = normal(entry.text)
        place = _PLACE.match(line)
        if place:
            text = place.group(1).strip().strip("'\"")
            text = text.rstrip("\\/") if len(text) > 3 else text
            kind, key = "places", _place_key(text)
        elif by_a_tool(line):
            kind, key, text = "tools", line, line
        elif len(line) < 8 or " " not in line:
            continue
        else:
            kind, key, text = "commands", line, entry.text
        seen = buckets[kind].setdefault(key, Seen(text, key=key))
        seen.count += 1
        seen.last = number
        seen.at = entry.at or seen.at
        seen.text = text  # the latest way it was written
        if by_date:
            seen.score += 0.5 ** ((newest - (entry.at or oldest)) / DAY / HALF_LIFE_DAYS)
        else:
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


_HOME = re.compile(r"^(?:~|\$HOME|\$\{HOME\}|\$env:USERPROFILE|%USERPROFILE%)(?=$|[\\/])", re.IGNORECASE)


def folders(places: list[Seen]) -> tuple[list[tuple[str, int]], int]:
    """(full path, score) of the places that are folders of this machine, best first, and how many are not.

    `..` or `src` depend on where they were typed, which a history does not say: they are left out.
    """
    scores: dict[str, tuple[str, float]] = {}
    skipped = 0
    for place in places:
        target = _HOME.sub(lambda _: str(Path.home()), place.text)
        if os.name == "nt":
            target = re.sub(r"^/([a-zA-Z])(?=/|$)", r"\1:/", target)  # Git Bash writes C:\ as /c/
        if not os.path.isabs(target) or not os.path.isdir(target):
            skipped += 1
            continue
        full = os.path.normpath(target)
        key = os.path.normcase(full)
        scores[key] = (full, scores.get(key, ("", 0.0))[1] + place.score)
    best = sorted(scores.values(), key=lambda pair: (-pair[1], pair[0]))
    return [(full, max(1, round(score))) for full, score in best], skipped
