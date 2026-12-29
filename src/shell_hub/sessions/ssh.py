"""Sessions on a server: ssh, then tmux or Zellij when the server has one of them.

Nothing of the hub is installed there. What is sent is a line of plain sh, given to `sh -c` because the shell of the
account may be fish or another.
"""

from __future__ import annotations

import re
import shlex
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass

from ..errors import StoreError
from ..messages import t
from .places import name_for

SHELL = "ssh"  # what State.shell says of such a session
# How ssh ends when it could not connect, or no longer hears the server. The ssh of Windows says -1 for a cut one.
LOST = (255, 0xFFFFFFFF)

# A dead connection is noticed after two minutes, instead of a window frozen for ever.
_ALIVE = ["-o", "ServerAliveInterval=30", "-o", "ServerAliveCountMax=4"]
# A command given to ssh does not read the user's profile, where these folders are often added.
_PATH = ('PATH="$PATH:/usr/local/bin:/opt/homebrew/bin:/home/linuxbrew/.linuxbrew/bin:/snap/bin'
         ':$HOME/.local/bin:$HOME/.cargo/bin"; export PATH; ')
_HAS = "command -v {} >/dev/null 2>&1"
_NONE = "none"
_ANSI = re.compile(r"\x1b\[[\d;]*m")
_ZELLIJ = re.compile(r"(?P<name>.+?) \[Created (?P<age>.+?) ago\](?P<rest>.*)")


@dataclass
class Remote:
    """One session found on a server."""

    name: str
    status: str
    age: float | str  # seconds, or as Zellij writes it
    kind: str
    folder: str


def _ssh() -> str:
    found = shutil.which("ssh")
    if not found:
        raise StoreError(t("{shell} was not found on this computer", shell="ssh"))
    return found


def checked_host(host: str) -> str:
    """ssh would read a leading dash as an option, and some options run a program."""
    if not host or host.startswith("-") or re.search(r"[\s\x00-\x1f]", host):
        raise StoreError(t("{host!r} is not a server for ssh", host=host))
    return host


def session_name(host: str) -> str:
    """The name of a session opened on this server without a name."""
    host = host.removeprefix("ssh://").rpartition("@")[2]
    return name_for(re.sub(r":\d+/?$", "", host))


def _on_server(script: str) -> str:
    return "exec sh -c " + shlex.quote(_PATH + script)


def _through_a_waiting_room(name: str) -> str:
    """The ssh of Windows may write twice what it was writing when the console changes screen (its issue 2275). There
    tmux asks the terminal what it is, gets two answers, and takes the second one for keys: `61;6;7;21...` typed in the
    shell. So the window first opens a session made for this, where such keys are lost, then goes to the real one.

    When to go: a terminal answers in order. Once it has answered a question of ours, asked straight to it after those
    of tmux, nothing is left to come. It has five seconds, for a slow computer or a slow line."""
    room = ('stty raw -echo min 0 time 50; clear; sleep 1; printf "\\033[5n" >"$2"; heard=; '
            'while part=$(dd bs=200 count=1 2>/dev/null) && [ -n "$part" ]; do heard=$heard$part; '
            'case $heard in *"[0n"*) break;; esac; done; '
            '"$0" new-session -d -s "$1" 2>/dev/null; exec "$0" switch-client -t "=$1"')
    return (f'exec tmux -u new-session -s "hub-opening-$$" sh -c {shlex.quote(room)} "$(command -v tmux)" {name} "$(tty)" '
            "\\; set-option status off")


def attach_script(name: str, windows: bool = sys.platform == "win32") -> str:
    """Find the session of this name or make it. An existing one wins, then tmux, then Zellij, then a plain shell."""
    tmux, zellij = _HAS.format("tmux"), _HAS.format("zellij")
    name = shlex.quote(name)
    told = shlex.quote(t("neither tmux nor Zellij on this server: what runs here stops if the connection is cut"))
    join_tmux, join_zellij = f"exec tmux -u new-session -A -s {name}", f"exec zellij attach --create {name}"
    if windows:
        join_tmux = _through_a_waiting_room(name)
    return (f"if {tmux} && tmux has-session -t ={name} 2>/dev/null; then {join_tmux}; fi; "
            f"if {zellij} && zellij list-sessions --short 2>/dev/null | grep -qxF -e {name}; then {join_zellij}; fi; "
            f"if {tmux}; then {join_tmux}; fi; "
            f"if {zellij}; then {join_zellij}; fi; "
            f"printf '%s\\n' {told}; exec \"${{SHELL:-sh}}\" -l")


def attach_command(host: str, name: str) -> list[str]:
    return [_ssh(), "-t", *_ALIVE, "--", checked_host(host), _on_server(attach_script(name))]


def host_of(command: list[str]) -> str:
    """The server of a command made by attach_command."""
    return command[-2]


LIST_SCRIPT = (
    f"found=; if {_HAS.format('tmux')}; then found=1; tmux -u list-sessions "
    "-F 'tmux|#{session_attached}|#{session_created}|#{session_name}|#{session_path}' 2>/dev/null; fi; "
    f"if {_HAS.format('zellij')}; then found=1; zellij list-sessions --no-formatting 2>/dev/null "
    "| sed 's/^/zellij|/'; fi; "
    f"if [ -z \"$found\" ]; then echo {_NONE}; fi; date +'now|%s'")


def read_list(text: str, now: float) -> list[Remote] | None:
    """What LIST_SCRIPT wrote; None when the server has neither tmux nor Zellij. Its profile may write lines too."""
    lines = [_ANSI.sub("", line) for line in text.splitlines()]
    if _NONE in lines:
        return None
    for line in lines:
        if re.fullmatch(r"now\|\d+", line):
            now = int(line[4:])  # the clock of the server, which dated its sessions
    found = []
    for line in lines:
        kind, _, rest = line.partition("|")
        if kind == "tmux" and len(parts := rest.split("|", 3)) == 4 and parts[1].isdigit():
            attached, created, name, folder = parts
            status = t("waiting") if attached == "0" else t("open")
            found.append(Remote(name, status, now - int(created), "tmux", folder))
        elif kind == "zellij" and (match := _ZELLIJ.fullmatch(rest.strip())):
            # Zellij does not say whether a window shows it.
            status = t("stopped") if "EXITED" in match["rest"] else "-"
            found.append(Remote(match["name"], status, match["age"], "zellij", ""))
    return found


def list_on(host: str) -> list[Remote] | None:
    # stdin and stderr stay those of the window: ssh may ask for a password, or say why it fails.
    done = subprocess.run([_ssh(), "-o", "ConnectTimeout=15", "--", checked_host(host), _on_server(LIST_SCRIPT)],
                          stdout=subprocess.PIPE, encoding="utf-8", errors="replace")
    if done.returncode:
        raise StoreError(t("no answer from {host} (ssh ended with code {code})", host=host, code=done.returncode))
    return read_list(done.stdout, time.time())
