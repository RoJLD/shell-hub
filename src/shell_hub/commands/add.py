"""hub add: add a recipe."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from ..history import history_file
from ..secrets import looks_secret
from ..store import (
    SHELLS,
    Recipe,
    StoreError,
    load,
    new_problems,
    put,
    store_file,
)
from ._common import Tty, detect_shell, one_line, values

_ZSH_ENTRY = re.compile(r"^: \d+:\d+;")
_HUB = re.compile(r"^(?:\S*[\\/])?hub(?:\.exe)?(?:\s|$)")


def _zsh_text(raw: bytes) -> str:
    """zsh writes some bytes of an accented letter as 0x83 followed by the byte xor 32."""
    out, escaped = bytearray(), False
    for byte in raw:
        if escaped:
            out.append(byte ^ 32)
            escaped = False
        elif byte == 0x83:
            escaped = True
        else:
            out.append(byte)
    return out.decode("utf-8", "replace")


def last_command(path: Path, shell: str) -> str | None:
    """The last command of a history file that is not a call to the hub itself."""
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise StoreError(f"{path}: {exc}") from exc
    text = _zsh_text(raw) if shell == "zsh" else raw.decode("utf-8", "replace")
    more = {"pwsh": "`", "zsh": "\\"}.get(shell)  # what ends a line that goes on
    commands: list[str] = []
    going_on = False
    for line in text.split("\n"):
        line = line.rstrip("\r")
        if shell == "zsh" and not going_on:
            line = _ZSH_ENTRY.sub("", line)
        if shell == "bash" and re.fullmatch(r"#\d+", line):  # a date, with HISTTIMEFORMAT
            continue
        goes_on = bool(more) and line.endswith(more)
        body = line[:-1] if goes_on else line
        if going_on:
            commands[-1] += "\n" + body
        else:
            commands.append(body)
        going_on = goes_on
    for command in reversed(commands):
        if command.strip() and not _HUB.match(command.strip()):
            return command.strip()
    return None


def _with_params(command: str, params: dict[str, dict]) -> str:
    """Put {{name}} where the value of each parameter stands as a whole word in the command."""
    for name, spec in params.items():
        value = str(spec.get("default") or "")
        if value and "{{" + name + "}}" not in command:
            command = re.sub(rf"(?<!\w){re.escape(value)}(?!\w)", lambda _: "{{" + name + "}}", command)
    return command


def _from_history(args: argparse.Namespace, shell: str, params: dict[str, dict]) -> str:
    path = Path(args.history_file) if args.history_file else history_file(shell)
    if path is None or not path.is_file():
        raise StoreError(f"no history file found for {shell}: pass --history-file, or the command with --{shell}")
    command = last_command(path, shell)
    if command is None:
        raise StoreError(f"{path}: no command there")
    if looks_secret(command) and not args.force:
        raise StoreError("the last command looks like it holds a secret: add it by hand with a {{parameter}} instead")
    command = _with_params(command, params)
    tty = Tty()
    try:
        tty.say(f"last command in {path}:")
        tty.say(f"  {one_line(command)}")
        if shell in ("bash", "zsh"):
            tty.say(f"hub: not that one? {shell} may write its history only when it closes: run "
                    f"`{'history -a' if shell == 'bash' else 'fc -AI'}`, then this again")
        answer = "y" if args.yes else tty.ask("hub> make a recipe of it? [y/N] ")
    finally:
        tty.close()
    if (answer or "").lower() not in ("y", "yes", "o", "oui"):
        raise StoreError("nothing added")
    return command


def _params(args: argparse.Namespace) -> dict[str, dict]:
    params: dict[str, dict] = {}
    for name, value in values(args.param).items():
        params[name] = {"default": value} if value else {}
    for name, listed in values(args.choices).items():
        params.setdefault(name, {})["choices"] = [c.strip() for c in listed.split(",") if c.strip()]
    for name, command in values(args.choices_from).items():
        params.setdefault(name, {})["choices_from"] = command
    for name in args.quote or []:
        params.setdefault(name, {})["quote"] = True
    return params


def cmd_add(args: argparse.Namespace) -> int:
    variants = {s: getattr(args, s) for s in SHELLS if getattr(args, s)}
    params = _params(args)
    path = store_file(args.file)
    if args.last:
        shell = args.shell or detect_shell()
        if shell in variants:
            raise StoreError(f"--last gives the {shell} spelling: leave out --{shell}")
        variants[shell] = _from_history(args, shell, params)
    recipe = Recipe(id=args.id, intent=args.intent, variants=variants, tags=args.tag or [], params=params,
                    danger=args.danger, notes=args.notes or "", aliases=args.alias or [],
                    see_also=args.see_also or [], needs={"": args.needs} if args.needs else {}, source=path)
    if any(looks_secret(v) for v in variants.values()) and not args.force:
        raise StoreError("a variant looks like it holds a secret: replace it with a {{parameter}}, or pass --force")
    existing = load()
    same = next((r for r in existing if r.id == recipe.id), None)
    if same and same.store != "personal":
        raise StoreError(f"{recipe.id} already comes from {same.store}: `hub edit {recipe.id}` makes your version of it")
    found = [p for p in new_problems(existing, existing + [recipe]) if not (args.force and "secret" in p)]
    if found:
        raise StoreError("; ".join(found))
    print(f"added {recipe.id} to {put(recipe, args.file)}")
    return 0


def register(sub) -> None:
    p = sub.add_parser("add", help="add a recipe to the store")
    p.add_argument("id")
    p.add_argument("intent")
    for shell in SHELLS:
        p.add_argument(f"--{shell}", metavar="COMMAND")
    p.add_argument("--last", action="store_true", help="take the last command typed, from the shell's history file")
    p.add_argument("--shell", choices=[s for s in SHELLS if s != "any"], help="with --last: the shell it was typed in")
    p.add_argument("--history-file", metavar="FILE", help="with --last: the history file to read")
    p.add_argument("-y", "--yes", action="store_true", help="with --last: do not ask to confirm")
    p.add_argument("-t", "--tag", action="append")
    p.add_argument("-p", "--param", action="append", metavar="name=default",
                   help="with --last, the value is replaced by {{name}} in the command")
    p.add_argument("--choices", action="append", metavar="name=a,b,c", help="the only values a parameter takes")
    p.add_argument("--choices-from", action="append", metavar="name=COMMAND",
                   help="a command whose lines are offered as values")
    p.add_argument("--quote", action="append", metavar="name", help="the parameter is one path or one address")
    p.add_argument("--alias", action="append", help="another name for the recipe")
    p.add_argument("--see-also", action="append", metavar="ID", help="a related recipe")
    p.add_argument("--needs", action="append", metavar="PROGRAM", help="a program the command calls")
    p.add_argument("--danger", action="store_true", help="the command deletes or overwrites")
    p.add_argument("--notes")
    p.add_argument("--file", default="local", help="file of the store to add to (default: local.yaml)")
    p.add_argument("--force", action="store_true", help="add even when a variant looks like a secret")
    p.set_defaults(run=cmd_add)
