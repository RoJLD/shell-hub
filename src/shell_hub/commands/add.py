"""hub add: add a recipe."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from .. import danger as effects
from .. import project
from ..history import history_file, read_entries
from ..messages import t
from ..secrets import looks_secret
from ..store import (
    PROJECT,
    SHELLS,
    Recipe,
    StoreError,
    load,
    new_problems,
    put,
    store_file,
)
from ._common import Tty, detect_shell, one_line, values
from .sync import recipe_leaks

_HUB = re.compile(r"^(?:\S*[\\/])?hub(?:\.exe)?(?:\s|$)")


def calls_hub(command: str) -> bool:
    return bool(_HUB.match(command))


def last_command(path: Path, shell: str) -> str | None:
    """The last command of a history file that is not a call to the hub itself."""
    try:
        entries = read_entries(path, shell)
    except OSError as exc:
        raise StoreError(f"{path}: {exc}") from exc
    return next((e.text for e in reversed(entries) if not calls_hub(e.text)), None)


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
        raise StoreError(t("no history file found for {shell}: pass --history-file, or the command with --{shell}",
                           shell=shell))
    command = last_command(path, shell)
    if command is None:
        raise StoreError(t("{path}: no command there", path=path))
    if looks_secret(command) and not args.force:
        raise StoreError(t("the last command looks like it holds a secret: add it by hand with a {{parameter}} instead"))
    command = _with_params(command, params)
    tty = Tty()
    try:
        tty.say(t("last command in {path}:", path=path))
        tty.say(f"  {one_line(command)}")
        if shell in ("bash", "zsh"):
            tty.say(t("hub: not that one? {shell} may write its history only when it closes: run `{command}`, "
                      "then this again", shell=shell, command="history -a" if shell == "bash" else "fc -AI"))
        answer = "y" if args.yes else tty.ask(t("hub> make a recipe of it? [y/N] "))
    finally:
        tty.close()
    if (answer or "").lower() not in ("y", "yes", "o", "oui"):
        raise StoreError(t("nothing added"))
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


def _project_folder() -> Path:
    """Where the current project keeps its recipes. The person must have read those already there."""
    top = project.root()
    folder = project.folder(top)
    if top is None or folder is None:
        raise StoreError(t("--project writes in the git repo of the current folder, and there is none here"))
    if folder.is_dir() and not project.answer(top):
        raise StoreError(t("this project already has recipes you have not accepted: run `hub project trust` first"))
    return folder


def cmd_add(args: argparse.Namespace) -> int:
    folder = _project_folder() if args.project else None
    file = args.file or (project.FILE if folder else "local")
    variants = {s: getattr(args, s) for s in SHELLS if getattr(args, s)}
    params = _params(args)
    path = store_file(file, folder)
    if args.last:
        shell = args.shell or detect_shell()
        if shell in variants:
            raise StoreError(t("--last gives the {shell} spelling: leave out --{shell}", shell=shell))
        variants[shell] = _from_history(args, shell, params)
    recipe = Recipe(id=args.id, intent=args.intent, variants=variants, tags=args.tag or [], params=params,
                    danger=bool(args.danger), notes=args.notes or "", aliases=args.alias or [],
                    see_also=args.see_also or [], needs={"": args.needs} if args.needs else {}, source=path)
    guessed = list(dict.fromkeys(e for s, v in variants.items() for e in effects.guess(v, s)))
    if args.danger is None:
        recipe.danger = bool(guessed)
    if any(looks_secret(v) for v in variants.values()) and not args.force:
        raise StoreError(t("a variant looks like it holds a secret: replace it with a {{parameter}}, or pass --force"))
    existing = load()
    if folder:
        recipe.store = f"{PROJECT}{project.name()}"
        if recipe_leaks(recipe) and not args.force:
            raise StoreError(t("this recipe looks like it holds a secret, and the project's repo would share it: replace "
                               "it with a {{parameter}}, or pass --force"))
        # a project may have its own version of a recipe found elsewhere: it wins there, and there only
        existing = [r for r in existing if r.of_project or r.id != recipe.id]
    same = next((r for r in existing if r.id == recipe.id), None)
    if same and same.of_project and not folder:
        raise StoreError(t("{id} is already a recipe of this project: `hub edit {id}` changes it", id=recipe.id))
    if same and not same.writable:
        raise StoreError(t("{id} already comes from {store}: `hub edit {id}` makes your version of it", id=recipe.id,
                           store=same.store))
    found = [p for p in new_problems(existing, existing + [recipe]) if not (args.force and "secret" in p)]
    if found:
        raise StoreError("; ".join(found))
    print(t("added {id} to {path}", id=recipe.id, path=put(recipe, file)))
    if guessed and args.danger is None:
        print(t("marked as dangerous, since it seems to do this: {effects}. If not: add it with --no-danger",
                effects=effects.said(guessed)), file=sys.stderr)
    if folder:
        project.remember(folder.parent, True)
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
    p.add_argument("--danger", action=argparse.BooleanOptionalAction, default=None,
                   help="the command deletes or overwrites (default: guessed)")
    p.add_argument("--notes")
    p.add_argument("--project", action="store_true", help="keep it in the current git repo (.hub/), for this project only")
    p.add_argument("--file", help="file of the store to add to (default: local.yaml, or recipes.yaml with --project)")
    p.add_argument("--force", action="store_true", help="add even when a variant looks like a secret")
    p.set_defaults(run=cmd_add)
