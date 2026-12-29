"""The lot in progress in the Brain, read from its files and never written.

The Brain keeps a project's work as YAML in git (`notes/graph/nodes/*.yaml`, one list of nodes per file, a file per
item in a large store). The hub reads three things there:
- the item the current git branch names, when it is still open;
- the current wave: the first one not closed;
- in a small store, the items in progress. A large one keeps dozens of them open for weeks, so they do not say what
  is being done now, and reading its thousands of files would hold the picker back.

The store is the current repo's own, else the one of the personal brain this machine runs (`~/.brain/personal.json`,
written by the Brain's installer). Anything missing or unreadable gives nothing: the picker opens all the same.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from . import project
from .messages import t

STORE = Path("notes", "graph", "nodes")
OPEN = ("todo", "doing", "blocked")
TITLE = 60  # characters of a title on the picker's line: some run over several hundred
SMALL = 60  # files: above, only the waves and the item of the branch are read
LARGEST = 2_000_000  # bytes: a bigger file is no list of work items
_Loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
_ENTRY = re.compile(r"^(?=- )", re.MULTILINE)
_APP_SUFFIX = re.compile(r"-(?=[0-9a-f]*[0-9])[0-9a-f]{6,}$")  # what the Claude app adds to a branch's name


@dataclass
class Item:
    id: str
    title: str
    status: str = ""
    lot: str = ""


@dataclass
class Lot:
    project: str
    branch: Item | None = None  # the item the current branch names
    wave: Item | None = None
    doing: list[Item] = field(default_factory=list)


def _clean(value: object) -> str:
    """One line, without what could move or hide something on the terminal: a stranger may have written it."""
    return "".join(c if c.isprintable() else " " for c in str(value or "")).strip()


def _personal() -> Path | None:
    """The personal brain of this machine, as the Brain itself finds it."""
    named = os.environ.get("BRAIN_PERSONAL")
    if named:
        return Path(named).expanduser()
    home = Path(os.environ.get("BRAIN_HOME") or Path.home() / ".brain").expanduser()
    try:
        root = json.loads((home / "personal.json").read_text(encoding="utf-8-sig")).get("root")
    except (OSError, ValueError, AttributeError):
        return None
    return home / root if isinstance(root, str) and root else None


def _branch(top: Path | None) -> str:
    """The current branch, read from git's files: starting git takes longer than all the rest."""
    if top is None:
        return ""
    git = top / ".git"
    try:
        if git.is_file():  # a worktree
            git = top / git.read_text(encoding="utf-8").removeprefix("gitdir:").strip()
        head = (git / "HEAD").read_text(encoding="utf-8").strip()
    except (OSError, ValueError):
        return ""
    return head.removeprefix("ref: refs/heads/") if head.startswith("ref: ") else ""


def _named_by(branch: str, ids: list[str]) -> str | None:
    """The item a branch names: `wi-x`, `x`, or the end of one id only. The Claude app's suffix is left out."""
    last = branch.rsplit("/", 1)[-1]
    for name in dict.fromkeys((last, _APP_SUFFIX.sub("", last))):
        for exact in (name, f"wi-{name}"):
            if exact.startswith("wi-") and exact in ids:
                return exact
        ends = [i for i in ids if i.startswith("wi-") and i.endswith(f"-{name}")] if "-" in name else []
        if len(ends) == 1:
            return ends[0]
    return None


def _nodes(path: Path, *words: str) -> list[dict]:
    """The nodes of a file whose text holds one of `words`: only those are parsed, YAML being the slow part."""
    try:
        if path.stat().st_size > LARGEST:
            return []
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, ValueError):
        return []
    found = []
    for entry in _ENTRY.split(text):
        if not entry.startswith("- ") or not any(word in entry for word in words):
            continue
        try:
            read = yaml.load(entry, Loader=_Loader)  # noqa: S506 (a safe loader)
        except (yaml.YAMLError, ValueError, RecursionError):
            continue
        found += [n for n in read if isinstance(n, dict) and n.get("id")] if isinstance(read, list) else []
    return found


def _props(node: dict) -> dict:
    props = node.get("props")
    return props if isinstance(props, dict) else {}


def _item(node: dict) -> Item:
    return Item(_clean(node["id"]), _clean(node.get("title")) or _clean(node["id"]), _clean(node.get("status")),
                _clean(_props(node).get("lot")))


def _order(wave: dict) -> tuple:
    """Waves by their number, else by their release."""
    props = _props(wave)
    seq = str(props.get("seq") or "")
    release = tuple(int(n) for n in re.findall(r"\d+", str(props.get("release") or wave["id"])))
    return (0, int(seq), release) if seq.isdecimal() else (1, 0, release)


def _read(top: Path, branch: str) -> Lot:
    files = {p.stem: p for p in sorted((top / STORE).glob("*.yaml")) if not p.name.startswith("_generated")}
    small = len(files) <= SMALL
    lot = Lot(_clean(project.name(top)))
    looked = [p for stem, p in files.items() if small or stem.startswith(("wave", "work"))]
    nodes = [n for p in looked for n in _nodes(p, "wave", "WorkItem")]
    items = {str(n["id"]): n for n in nodes if n.get("type") == "WorkItem"}
    named = _named_by(branch, [*items, *files]) if branch else None
    if named and named not in items:
        items.update((str(n["id"]), n) for n in _nodes(files[named], named) if n["id"] == named)
    if named in items and items[named].get("status") in OPEN:
        lot.branch = _item(items[named])
    waves = [n for n in nodes if _props(n).get("kind") == "wave" and n.get("status") == "pending"]
    if waves:
        lot.wave = _item(min(waves, key=_order))
    if small:
        lot.doing = [_item(n) for n in items.values() if n.get("status") == "doing"]
    return lot


def current() -> Lot | None:
    """The lot in progress where the person is, or None: no Brain here, nothing in progress, or HUB_BRAIN=off."""
    if os.environ.get("HUB_BRAIN", "").lower() in ("off", "0", "no"):
        return None
    here = project.root()
    try:
        top = next((p for p in (here, _personal()) if p and (p / STORE).is_dir()), None)
        lot = _read(top, _branch(here)) if top else None
    except OSError:
        return None
    return lot if lot and (lot.branch or lot.wave or lot.doing) else None


def _said(item: Item) -> str:
    title = item.title if len(item.title) <= TITLE else item.title[: TITLE - 1].rstrip() + "…"
    return (t("lot {lot}", lot=item.lot) + ", " if item.lot else "") + title


def line(lot: Lot | None) -> str:
    """The lot on one line for the picker: the item of the branch, else what is in progress; then the wave."""
    if lot is None:
        return ""
    parts = []
    if lot.branch:
        parts.append(_said(lot.branch))
    elif lot.doing:
        more = len(lot.doing) - 1
        parts.append(_said(lot.doing[0]) + (" " + t("(+{count} in progress)", count=more) if more else ""))
    if lot.wave:
        parts.append(lot.wave.title)
    return f"{lot.project}: " + " · ".join(parts)
