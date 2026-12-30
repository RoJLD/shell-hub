"""hub go: choose a folder in yazi or among those zoxide knows, and print the `cd` that goes there."""

from __future__ import annotations

import argparse
import contextlib
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from importlib import resources
from pathlib import Path

from .. import scripts
from ..messages import t
from ..store import StoreError
from ._common import SHELLS, Tty, detect_shell, in_git_bash_window
from .history import _word

_KEYS = {"pwsh": "go.ps1", "bash": "go.bash", "zsh": "go.zsh"}


def cd_line(folder: str, shell: str) -> str:
    """The line that goes to this folder in this shell."""
    word = _word(folder, shell)
    if shell == "cmd":
        return f"cd /d {word}"  # without /d, cmd stays on its drive
    if shell == "pwsh" and set(folder) & set("[]*?`"):
        return f"Set-Location -LiteralPath {word}"  # cd would read these characters as a pattern
    return f"cd {word}"


def known_folders(words: list[str]) -> list[str]:
    """The folders zoxide knows that match these words, the most used first."""
    done = subprocess.run(["zoxide", "query", "--list", "--", *words], stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    return [line for line in done.stdout.splitlines() if line.strip()]


@contextlib.contextmanager
def _screen() -> Iterator[dict[str, int]]:
    """The terminal for a full-screen program, even when a key binding captures our output."""
    if os.environ.get("HUB_NO_TTY") or (sys.stdin.isatty() and sys.stdout.isatty()):
        yield {}
        return
    names = {"stdin": "CONIN$", "stdout": "CONOUT$"} if os.name == "nt" else {"stdin": "/dev/tty", "stdout": "/dev/tty"}
    opened: dict[str, int] = {}
    try:
        try:
            for stream, name in names.items():
                opened[stream] = os.open(name, os.O_RDWR)
        except OSError as exc:
            raise StoreError(t("no terminal to open yazi in ({exc})", exc=exc)) from exc
        yield opened
    finally:
        for handle in opened.values():
            os.close(handle)


def browse(start: str) -> str | None:
    """Open yazi in this folder. The folder it was left in, or None when left with Q."""
    with tempfile.TemporaryDirectory(prefix="hub-go-") as folder:
        left = Path(folder) / "cwd"
        try:
            with _screen() as streams:
                code = subprocess.run(["yazi", start, f"--cwd-file={left}"], **streams).returncode  # type: ignore[call-overload]
        except OSError as exc:
            raise StoreError(t("yazi did not start: {exc}", exc=exc)) from exc
        if code != 0:
            raise StoreError(t("yazi ended with code {code}", code=code))
        # yazi writes the path alone, without a line break; Q writes nothing.
        return os.fsdecode(left.read_bytes()) or None if left.is_file() else None


def _choose(folders: list[str], tty: Tty, limit: int = 15) -> str | None:
    shown = folders[:limit]
    tty.say()  # leave the prompt line
    for i, folder in enumerate(shown, 1):
        tty.say(f"{i:>3}  {folder}")
    if len(folders) > limit:
        tty.say(t("     … {count} more: type more words to narrow", count=len(folders) - limit))
    answer = tty.ask(t("hub> number (1-{last}), empty to cancel: ", last=len(shown)))
    if not answer or not answer.isdecimal() or not 1 <= int(answer) <= len(shown):
        return None
    return shown[int(answer) - 1]


def _same(one: str, other: str) -> bool:
    return os.path.normcase(os.path.normpath(one)) == os.path.normcase(os.path.normpath(other))


def cmd_go(args: argparse.Namespace) -> int:
    if args.init:
        script = resources.files("shell_hub").joinpath("shell").joinpath(_KEYS[args.init])
        sys.stdout.write(script.read_text(encoding="utf-8"))
        return 0
    try:
        return _go(args)
    except StoreError as exc:
        if "HUB_QUERY" not in os.environ:
            raise
        # Called by the key: PowerShell drops what a key handler writes to stderr, so speak to the terminal itself,
        # and leave the prompt line first.
        tty = Tty()
        try:
            tty.say(f"\nhub: {exc}")
        finally:
            tty.close()
        return 2


def _go(args: argparse.Namespace) -> int:
    scripts.refresh()
    shell = args.shell or detect_shell()
    # The key binding passes the line through the environment, as Ctrl+G does.
    typed = " ".join(args.words) or os.environ.get("HUB_QUERY", "")
    typed = typed.strip()
    yazi, zoxide = shutil.which("yazi"), shutil.which("zoxide")
    if not yazi and not zoxide:
        raise StoreError(t("hub go needs yazi, to browse, or zoxide, for the folders you use: "
                           "https://yazi-rs.github.io/docs/installation, https://github.com/ajeetdsouza/zoxide"))
    if yazi and in_git_bash_window():
        # That window is a pipe for a Windows program: yazi would open on a hidden console and wait for ever.
        if not zoxide:
            raise StoreError(t("yazi cannot open in the window of Git Bash: use Git Bash in Windows Terminal"))
        yazi = None
    here = os.getcwd()
    if typed and os.path.isdir(os.path.expanduser(typed)):
        folders = [os.path.abspath(os.path.expanduser(typed))]
    elif typed and not zoxide:
        raise StoreError(t("only zoxide can find a folder from words, and it is not installed; "
                           "without words, yazi opens here"))
    elif zoxide and (typed or not yazi):
        folders = known_folders(typed.split())
        if not folders:
            # Nothing is opened: the line may be a command, which the `cd` would replace.
            raise StoreError(t("zoxide knows no folder for « {words} »", words=typed) if typed
                             else t("zoxide knows no folder yet: see hub history --zoxide"))
    else:
        folders = [here]
    if yazi:
        chosen = browse(folders[0])
    else:
        tty = Tty()
        try:
            chosen = _choose(folders, tty)
        finally:
            tty.close()
    if chosen is None or _same(chosen, here):
        return 1  # nothing to write: the line stays as it is
    print(cd_line(chosen, shell))
    return 0


def register(sub) -> None:
    p = sub.add_parser(
        "go", help="choose a folder in yazi or among those zoxide knows, and print the cd that goes there")
    p.add_argument("words", nargs="*", metavar="WORD",
                   help="start in the folder zoxide knows by these words (default: $HUB_QUERY, else this folder)")
    p.add_argument("--shell", choices=SHELLS)
    p.add_argument("--init", choices=sorted(_KEYS), help="print the script that puts this on Ctrl+O")
    p.set_defaults(run=cmd_go)
