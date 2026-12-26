"""Guess the parts of a typed command that change from one use to the next.

Only a proposal: `hub history --add` shows each guess and a person keeps, renames or refuses it.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

_POSIX_WORD = re.compile(r""""(?:\\.|[^"\\])*"|'[^']*'|(?:\\.|[^\s"'|;&<>()\\])+""", re.DOTALL)
_OTHER_WORD = re.compile(r""""[^"]*"|'[^']*'|[^\s"'|;&<>()]+""")
_URL = re.compile(r"[a-z][a-z0-9+.-]*://\S+", re.IGNORECASE)
_LOGIN = re.compile(r"[\w.-]+@[\w.-]+")
_PATH = re.compile(r"(?:~|\.{1,2}|[A-Za-z]:)?[\\/].+")
_FILE = re.compile(
    r"[\w.-]+\.(?:txt|md|csv|tsv|json|ya?ml|toml|ini|cfg|conf|log|xml|html?|css|jsx?|tsx?|py|ipynb|ps1|sh|bat|sql|db"
    r"|sqlite3?|zip|tar|t?gz|bz2|xz|7z|rar|pdf|docx?|xlsx?|pptx?|png|jpe?g|gif|svg|webp|mp[34]|mkv|mov|wav|exe|msi|jar"
    r"|rs|go|java|c|cpp|h)", re.IGNORECASE)
_PORT_FLAG = re.compile(r"^(?:--?\w*port|-LocalPort|-RemotePort)$", re.IGNORECASE)
_COUNT_FLAG = re.compile(r"^(?:-n|-c|--tail|--lines|--max-count|-Tail|-First|-Last|-TotalCount)$", re.IGNORECASE)
_DANGER = re.compile(
    r"(?<![-\w.])(?:rm|rmdir|del|erase|rd|dd|mkfs\S*|shred|truncate|prune|Remove-Item|Clear-Content|Format-Volume)(?=\s|$)"
    r"|\bgit\s+(?:reset\s+--hard|clean\b|push\b.*\s(?:-f\b|--force))|\bdrop\s+(?:table|database)\b|-delete\b",
    re.IGNORECASE)


@dataclass
class Guess:
    name: str
    value: str
    quote: bool
    spans: list[tuple[int, int]]


def _kind(value: str, flag: str, program: str, shell: str) -> tuple[str, int, bool] | None:
    """(name, where the value starts, quoted when it needs it) or None when the word is not a parameter."""
    if _URL.fullmatch(value):
        return "url", 0, True
    if program in ("ssh", "scp", "sftp", "ssh-copy-id") and _LOGIN.fullmatch(value):
        return "host", 0, False
    if program == "git" and flag in ("-m", "--message"):
        return "message", 0, False
    if program in ("kill", "stop-process", "taskkill") and value.isdigit():
        return "pid", 0, False
    if re.fullmatch(r"\d{2,5}", value) and (
            _PORT_FLAG.match(flag) or (flag.lower() == "-p" and program in ("ssh", "scp", "nc"))):
        return "port", 0, False
    port = re.fullmatch(r"(?:localhost|127\.0\.0\.1)?:(?=\d{2,5}$)\d+", value)
    if port:
        return "port", value.index(":") + 1, False
    if value.isdigit() and _COUNT_FLAG.match(flag):
        return "count", 0, False
    if value.lower().startswith("/dev/") or (shell in ("cmd", "pwsh") and re.fullmatch(r"/[\w:?-]+", value)):
        return None  # /dev/null, or a switch such as /all
    if _PATH.fullmatch(value) or _FILE.fullmatch(value):
        return "path", 0, True
    return None


def parameters(command: str, shell: str) -> list[Guess]:
    """The likely parameters of a command, in order; the same value twice is one parameter."""
    posix = shell in ("bash", "zsh", "fish")
    out: list[Guess] = []
    program, flag, end = "", "", 0
    command = command if posix else command.replace("`\n", "  ")  # same length: a line that goes on is one command
    for word in (_POSIX_WORD if posix else _OTHER_WORD).finditer(command):
        if re.search(r"[|;&\n(]", command[end:word.start()]):
            program = flag = ""  # another command starts here
        glued = word.start() == end and end > 0  # x"y z": not a word of its own, unless after an equals sign
        text, start = word.group(0), word.start()
        before, previous_end, end = command[:start], end, word.end()
        after = command[end:end + 1]
        if not program:
            if re.fullmatch(r"\w+=\S*", text) or text in ("sudo", "time", "exec"):
                continue
            program = re.sub(r"\.exe$", "", re.split(r"[\\/]", text.strip("\"'"))[-1]).lower()
            continue
        quote = text[0] if text[0] in "\"'" else ""
        value = text[1:-1] if quote else text
        start += len(quote)
        this_flag = flag
        flag = text if text.startswith("-") else ""
        if glued and not before.endswith("="):
            continue
        if after in ("'", '"') and after:
            continue
        option = re.match(r"(--?[\w-]+)=(.+)", value) if not quote else None
        if option:
            this_flag, value = option.group(1), option.group(2)
            start += option.start(2)
        elif glued:
            joined = re.search(r"(--?[\w-]+)=$", command[:previous_end])
            this_flag = joined.group(1) if joined else ""
        if not value or re.search(r"[*?$`%{}\[\]\n]", re.sub(r"[?%]", "", value) if _URL.fullmatch(value) else value):
            continue  # a pattern or a variable: the shell reads it, and it is rarely what changes
        if (posix and "\\" in value) or (shell == "cmd" and "%" in value):
            continue
        kind = _kind(value, this_flag, program, shell)
        if kind is None:
            continue
        name, skip, needs_quote = kind
        value, span = value[skip:], (start + skip, start + len(value))
        same = next((g for g in out if g.value == value and g.name.rstrip("0123456789") == name), None)
        if same:
            same.spans.append(span)
            continue
        rank = sum(g.name.rstrip("0123456789") == name for g in out) + 1
        out.append(Guess(name if rank == 1 else f"{name}{rank}", value, needs_quote, [span]))
    return out


def template(command: str, kept: list[Guess]) -> tuple[str, dict[str, dict]]:
    """The command with `{{name}}` in place of each kept value, and the parameters of the recipe."""
    spans = sorted(((start, end, g.name) for g in kept for start, end in g.spans), reverse=True)
    for start, end, name in spans:
        command = command[:start] + "{{" + name + "}}" + command[end:]
    params = {g.name: {"default": g.value, **({"quote": True} if g.quote else {})} for g in kept}
    return command, params


def dangerous(command: str) -> bool:
    """True when the command looks like it deletes or overwrites."""
    return bool(_DANGER.search(command))


def slug(intent: str, taken: set[str]) -> str:
    """A free recipe id made from the first words of the intent."""
    plain = unicodedata.normalize("NFKD", intent).encode("ascii", "ignore").decode().lower()
    base = "-".join(re.findall(r"[a-z0-9]+", plain)[:5]) or "recipe"
    name, number = base, 2
    while name in taken:
        name, number = f"{base}-{number}", number + 1
    return name
