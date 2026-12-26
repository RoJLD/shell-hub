"""hub edit: open one recipe in the editor."""

from __future__ import annotations

import argparse
import os
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path

from ..messages import t
from ..store import (
    Recipe,
    StoreError,
    dump,
    load,
    load_file,
    lookup,
    new_problems,
    put,
)
from ._common import Tty
from .mv import rename

_HEADER = "# Save and close to record the recipe. Leave it as it is to change nothing.\n"


def editor() -> list[str]:
    """$VISUAL, $EDITOR, else what the system has."""
    chosen = os.environ.get("VISUAL") or os.environ.get("EDITOR")
    if chosen:
        if Path(chosen).is_file():  # a path with spaces and no quotes
            return [chosen]
        words = shlex.split(chosen, posix=os.name != "nt")
        words = [w[1:-1] if len(w) > 1 and w[0] == w[-1] == '"' else w for w in words]
        found = shutil.which(words[0]) if words else None
        if found is None:
            raise StoreError(t("editor not found: {name}", name=chosen))
        return [found, *words[1:]]
    for name in ("notepad",) if os.name == "nt" else ("nano", "vim", "vi"):
        if shutil.which(name):
            return [shutil.which(name)]
    raise StoreError(t("no editor found: set EDITOR"))


def _read_back(draft: Path, recipe: Recipe, others: list[Recipe]) -> Recipe:
    content = load_file(draft)
    if len(content) != 1:
        raise StoreError(t("one recipe expected, {count} found", count=len(content)))
    edited = content[0]
    edited.source, edited.store = recipe.source, recipe.store
    found = new_problems([*others, recipe], [*others, edited])
    if found:
        raise StoreError("; ".join(found))
    return edited


def _drop_stale_marks(before: Recipe, after: Recipe) -> list[str]:
    """A spelling that changed is no longer one that someone saw working."""
    stale = []
    for mark in after.verified:
        shell, _, system = mark.partition("@")
        if mark in before.verified and before.variant_for(shell, system) != after.variant_for(shell, system):
            stale.append(mark)
    after.verified = [v for v in after.verified if v not in stale]
    return stale


def cmd_edit(args: argparse.Namespace) -> int:
    recipes = load()
    recipe = lookup(recipes, args.id)
    others = [r for r in recipes if r is not recipe]
    command = editor()
    folder = Path(tempfile.mkdtemp(prefix="hub-"))  # readable by this person only
    draft = folder / "recipe.yaml"
    draft.write_text(t(_HEADER) + dump([recipe]), encoding="utf-8", newline="\n")
    edited = None
    while edited is None:
        try:
            done = subprocess.run([*command, str(draft)])
        except OSError as exc:
            raise StoreError(f"{command[0]}: {exc}") from exc
        if done.returncode:
            raise StoreError(t("the editor ended with code {code}: nothing recorded, your text is in {draft}",
                               code=done.returncode, draft=draft))
        try:
            edited = _read_back(draft, recipe, others)
        except StoreError as exc:
            tty = Tty()
            try:
                tty.say(f"hub: {exc}")
                answer = tty.ask(t("hub> edit again? [Y/n] "))
            finally:
                tty.close()
            if answer is None or answer.lower() in ("n", "no", "non"):
                raise StoreError(t("nothing recorded, your text is in {draft}", draft=draft)) from exc
    shutil.rmtree(folder, ignore_errors=True)
    if edited.to_dict() == recipe.to_dict():
        print(t("nothing changed (an editor that opens a window needs its wait option, such as `code --wait`)"))
        return 0
    for mark in _drop_stale_marks(recipe, edited):
        print(t("the spelling changed: no longer verified in {mark}", mark=mark))
    path = put(edited, old_id=recipe.id)
    if edited.id != recipe.id:
        rename(recipe.id, edited.id)
    said = {"id": edited.id, "path": path}
    print(t("{id} recorded in {path}", **said) if recipe.store == "personal" else
          t("{id} recorded in {path}: your version now wins over the one from {store}", store=recipe.store, **said))
    return 0


def register(sub) -> None:
    p = sub.add_parser("edit", help="open a recipe in your editor; one from the seeds or a team becomes yours")
    p.add_argument("id")
    p.set_defaults(run=cmd_edit)
