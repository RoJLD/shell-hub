"""Guess whether a command deletes, overwrites or kills, from the names it calls.

A guess, not a proof: it reads names, not effects. It errs on the side of a warning, and a command it says
nothing about may still destroy something.
"""

from __future__ import annotations

import re

from .messages import t

# Where a command name can stand: at the start, after a separator, or after a word that runs what follows.
_START = (r"(?:^|[|;&({`!\n]|\b(?:sudo|doas|env|command|nohup|time|do|then|else|call|start|exec|busybox)\s"
          r"|\s-(?:exec|execdir|ok|okdir)\s|\bxargs\s(?:-\S+\s+(?:\d+\s+|\{\}\s+)?)*|(?:-c|-command|/c|/k)\s+[\"']?)"
          r"\s*(?:\w+=\S*\s+)*[\\@^]?(?:[\w.~/-]*/)?")


def _command(names: str, rest: str = "") -> re.Pattern:
    return re.compile(rf"{_START}(?:{names})(?:\.exe)?(?![\w.-]){rest}", re.IGNORECASE)


# Up to the end of this command of the line.
_ARGS = r"[^|;&\n]*?"

_DELETES = [
    _command(r"rm|rmdir|unlink|shred|del|erase|rd|ri|srm|trash|wipefs|deltree|rimraf"),
    re.compile(r"(?<![\w-])(?:Remove|Clear)-(?!Host\b|Variable\b)[A-Z]\w+", re.IGNORECASE),
    re.compile(r"\.Delete\(|\[System\.IO\.(File|Directory)\]::Delete", re.IGNORECASE),
    _command("find", _ARGS + r"\s-delete\b"),
    _command("rsync", _ARGS + r"\s--(delete|remove-source-files)"),
    _command("robocopy", _ARGS + r"\s/(mir|purge|move|mov)\b"),
    _command("git", r"(?:\s+-[cC]\s+\S+)*\s+(clean|reset\s" + _ARGS + r"--hard|branch\s" + _ARGS + r"(-d|--delete)\b|tag\s+(-d|--delete)\b"
             r"|stash\s+(drop|clear)|checkout\s" + _ARGS + r"--\s|checkout\s+(-f|\.)|restore|rm|reflog\s+expire"
             r"|worktree\s+remove|push\s" + _ARGS + r"(-d|--delete|-f|--force\S*|--mirror)(?!\w)|filter-branch)"),
    _command("docker|podman|docker-compose", _ARGS + r"\s(rm|rmi|prune|down\s" + _ARGS + r"(-v|--volumes))\b"),
    _command("kubectl|oc", _ARGS + r"\s(delete|drain|replace\s" + _ARGS + r"--force)\b"),
    _command("terraform|tofu|vagrant", _ARGS + r"\sdestroy\b"),
    _command("wsl", _ARGS + r"\s--unregister\b"),
    _command("reg|schtasks|sc|net|vssadmin|wbadmin|cmdkey", _ARGS + r"\s/?delete\b"),
    _command("apt|apt-get|dnf|yum|brew|winget|choco|scoop|snap|npm|pip3?|uv|cargo",
             _ARGS + r"\s(remove|purge|autoremove|uninstall)\b"),
    _command("userdel|groupdel"),
    _command("crontab", r"\s+-r\b"),
    re.compile(r"\b(DROP\s+(TABLE|DATABASE|SCHEMA)|TRUNCATE\s+TABLE|DELETE\s+FROM)\b", re.IGNORECASE),
]
_OVERWRITES = [
    _command(r"dd|mkfs(?:\.\w+)?|truncate|format|diskpart|fdisk|parted|cipher"),
    _command("mv|move|cp|copy|xcopy|ln", r"\s" + _ARGS + r"(?<=\s)(-\w*f\w*|--force|/y)(?![\w-])"),
    _command("sed|perl", _ARGS + r"\s(-[a-z]*i|--in-place)"),
    _command("tee", r"(?!" + _ARGS + r"\s(-\w*a|--append))"),
    _command("tar", _ARGS + r"\s--overwrite\b"),
    re.compile(r"(?<![\w-])(Set-Content|Format-Volume|Initialize-Disk|Clear-Disk)\b", re.IGNORECASE),
    re.compile(r"(?<![\w-])Out-File\b(?!" + _ARGS + r"\s-(Append|NoClobber))", re.IGNORECASE),
    re.compile(r"(?<![\w-])(Copy|Move|Rename)-Item(Property)?\b" + _ARGS + r"\s-Force\b", re.IGNORECASE),
    re.compile(r"(?<![\w-])(Expand|Compress)-Archive\b" + _ARGS + r"\s-Force\b", re.IGNORECASE),
    re.compile(r"\bWriteAll(Text|Lines|Bytes)\("),
    re.compile(r"\|\s*save\s" + _ARGS + r"(-f|--force)\b"),
]
_KILLS = [
    _command(r"kill|pkill|killall|taskkill|shutdown|reboot|halt|poweroff|tskill|spps"),
    re.compile(r"(?<![\w-])(Stop-(Process|Computer|Service)|Restart-Computer)\b", re.IGNORECASE),
]

# `> file`, but not `>> file`, `2>&1`, `> /dev/null`, nor the arrow and the comparison `=>`, `->`, `>=`.
_REDIRECT = re.compile(r"(?<![>=<-])(?:\d|&|\*)?>(?![>=&(])\|?\s*(?!/dev/(null|stdout|stderr|tty|tcp|udp)\b|nul\b|\$null\b)\S",
                       re.IGNORECASE)
_QUOTED = re.compile(r"\"(?:\\.|`.|[^\"\\`])*\"|'[^']*'", re.DOTALL)
_TESTS = re.compile(r"\[\[.*?\]\]|\(\(.*?\)\)", re.DOTALL)
_NESTED = re.compile(r"\s(-c|-command|/c)\s", re.IGNORECASE)


def _redirects(command: str, shell: str) -> bool:
    if shell == "nu":  # `>` compares there
        return bool(re.search(r"\b(o|out|e|err|o\+e|out\+err)>(?!>|\|)", command))
    # A `>` between quotes is text, unless another shell reads that text.
    bare = command if _NESTED.search(command) else _QUOTED.sub("q", command)
    return bool(_REDIRECT.search(_TESTS.sub("t", bare)))


def said(effects: list[str]) -> str:
    """What `guess` found, as words of a sentence."""
    words = {"deletes": t("deletes"), "overwrites": t("overwrites"), "kills": t("kills")}
    return t(" and ").join(words[e] for e in effects)


def guess(command: str, shell: str) -> list[str]:
    """What this command seems to do: "deletes", "overwrites", "kills"; empty when nothing shows."""
    shell = shell.partition("@")[0]  # bash@macos is bash
    out = []
    if any(p.search(command) for p in _DELETES):
        out.append("deletes")
    if any(p.search(command) for p in _OVERWRITES) or _redirects(command, shell):
        out.append("overwrites")
    if any(p.search(command) for p in _KILLS):
        out.append("kills")
    return out
