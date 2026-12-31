"""The favourites: recipes and scripts pinned at the top of the picker, in the order they were pinned.

They are kept in `~/.hub/marks.yaml`, so that `hub sync` takes them to the other machines.
"""

from __future__ import annotations

from .groups import Group
from .messages import t
from .store import Recipe, read_favourites, read_marks, write_marks

SHOWN = 8  # in the picker before anything is typed; the others are among the recipes


def _write(kept: list[str]) -> None:
    write_marks(*read_marks(), kept)


def pin(recipe: Recipe) -> None:
    _write([*read_favourites(), recipe.mark_key])
    recipe.favourite = True


def unpin(recipe: Recipe) -> None:
    _write([key for key in read_favourites() if key != recipe.mark_key])
    recipe.favourite = False


def renamed(old: str, recipe: Recipe) -> None:
    """Follow a recipe that changed its id. `old` is the `mark_key` it had."""
    kept = read_favourites()
    if old in kept:
        _write([recipe.mark_key if key == old else key for key in kept])


def ordered(recipes: list[Recipe]) -> list[Recipe]:
    """The favourites among these recipes, the first pinned first."""
    place = {key: i for i, key in enumerate(read_favourites())}
    return sorted((r for r in recipes if r.mark_key in place), key=lambda r: place[r.mark_key])


def groups(shell: str, recipes: list[Recipe]) -> list[Group]:
    """What the picker shows above the recipes."""
    found = ordered(recipes)
    return [Group(t("FAVOURITES"), found, shown=SHOWN)] if found else []
