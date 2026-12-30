"""The project a person is in: the git repo of the current folder, and the recipes it keeps in `.hub/`.

`.hub/*.yaml` at the root of a repo holds the recipes that make sense only there. They come with a clone, so anyone
may have written them: the hub reads them only once the person said so for this folder (`hub project trust`). The
answer is kept in `~/.hub/projects.yaml`, which never leaves the machine (`hub sync` does not send it).
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import yaml

from . import store
from .messages import t

FOLDER = ".hub"
FILE = "recipes"  # where `hub add --project` writes when no file is named
_WORKTREE = re.compile(r"^gitdir:\s*(.+)[\\/]\.git[\\/]worktrees[\\/][^\\/]+\s*$")


def root(folder: str = "") -> Path | None:
    """The top folder of the git repo the person is in, or that of this folder, or None."""
    try:
        here = Path(folder or Path.cwd()).resolve()
    except OSError:  # the current folder was deleted
        return None
    return next((folder for folder in (here, *here.parents) if (folder / ".git").exists()), None)


def name(top: Path | None = None) -> str | None:
    """The name of the current project: the folder of its repo, the same one from every git worktree."""
    top = top or root()
    if top is None:
        return None
    link = top / ".git"
    if link.is_file():
        try:
            found = _WORKTREE.match(link.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            found = None
        if found:
            return re.split(r"[\\/]", found.group(1))[-1]
    return top.name or None


def folder(top: Path | None = None) -> Path | None:
    """Where the current project keeps its recipes, there or not. None outside a repo, and in a home folder kept in
    git, whose `.hub` is the hub's own."""
    top = top or root()
    if top is None or (top / FOLDER).resolve() == store.hub_home().resolve():
        return None
    return top / FOLDER


def _answers_path() -> Path:
    return store.hub_home() / "projects.yaml"


def _key(top: Path) -> str:
    return os.path.normcase(str(top.resolve()))


def _answers() -> dict[str, bool]:
    path = _answers_path()
    if not path.is_file():
        return {}
    try:
        return {str(k): v is True for k, v in dict(yaml.safe_load(store.read_text(path)) or {}).items()}
    except (yaml.YAMLError, TypeError, ValueError) as exc:
        raise store.StoreError(f"{path}: {exc}") from exc


def answer(top: Path) -> bool | None:
    """True when the person trusts the recipes of this folder, False when they said no, None when never asked."""
    return _answers().get(_key(top))


def remember(top: Path, trusted: bool) -> None:
    store.write_yaml(_answers_path(), dict(sorted({**_answers(), _key(top): trusted}.items())))


def trusted_store() -> tuple[str, Path] | None:
    """(store name, folder) of the current project's recipes, when there are some the person trusts."""
    top = root()
    found = folder(top) if top else None
    if top is None or found is None or not found.is_dir() or not answer(top):
        return None
    return f"{store.PROJECT}{name(top)}", found


def notice() -> str | None:
    """What to say when the current project has recipes the person has not answered about yet."""
    top = root()
    found = folder(top) if top else None
    if top is None or found is None or not found.is_dir() or not store.files(found) or answer(top) is not None:
        return None
    return t("hub: this project has its own recipes, not read yet: `hub project trust` shows and accepts them, "
             "`hub project ignore` ends this message")
