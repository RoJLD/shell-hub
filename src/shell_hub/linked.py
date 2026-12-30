"""The item of the Brain a session is for, and what waits for the person on it: read from files, never written.

A session names its item as App Focus and the Brain's focus ledger do: `brain:<project>:<item id>`. The person chooses
it (`hub sessions lot`), else it is the open item that the branch of the session's folder names.

What waits is what `brain queue` lists for the item: the pending records of `records/ddr` that name it, its open
question (`props.open`) and what only its owner can do (`props.external_blocker`). The records are read beside the
item's store and in the personal brain, which can hold the decisions of another repo.
"""

from __future__ import annotations

import os
import re
from collections.abc import Iterator
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

import yaml

from . import brain, project
from .errors import StoreError
from .messages import t

CHOSEN, BRANCH = "chosen", "branch"
RECORDS = Path("records", "ddr")
KINDS = ("decision", "action", "permission")
TYPES = ("WorkItem", "Milestone")
_ID = re.compile(r"(?:wi|ms|wave)-[\w.-]+")


@dataclass
class Waiting:
    id: str
    kind: str  # one of KINDS
    title: str
    recommended: str = ""
    how: str = ""  # the command that answers it, "" when there is none


@dataclass
class Linked:
    ref: str
    project: str
    id: str
    title: str = ""  # "" when the item was not found
    status: str = ""
    chosen_by: str = CHOSEN  # CHOSEN by the person, or read in the name of the BRANCH
    pending: list[Waiting] = field(default_factory=list)

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass
class Place:
    """A project of the Brain: where its records are, and its stores."""

    name: str
    root: Path
    stores: list[Path]


def _off() -> bool:
    return os.environ.get("HUB_BRAIN", "").lower() in ("off", "0", "no")


def _registered(personal: Path) -> list[Place]:
    """The projects of the personal brain's registry that have a store on this machine."""
    try:
        read = yaml.load((personal / "projects.yaml").read_text(encoding="utf-8-sig"), Loader=brain._Loader)  # noqa: S506
    except (OSError, ValueError, yaml.YAMLError, RecursionError):
        return []
    found = []
    for name, entry in read.items() if isinstance(read, dict) else ():
        if not isinstance(entry, dict) or entry.get("access") == "read" or "tenant" in entry or "backlog" in entry:
            continue
        stores = entry.get("stores") or ["notes/graph"]
        root = personal / Path(str(entry.get("root") or ".")).expanduser()
        nodes = [root / str(s) / "nodes" for s in (stores if isinstance(stores, list) else [stores])]
        if any(n.is_dir() for n in nodes):
            found.append(Place(brain._clean(name), root, [n for n in nodes if n.is_dir()]))
    return found


def _places(folder: str = "") -> list[Place]:
    """The project of the folder first, then those of the personal brain."""
    personal = brain._personal()
    known = _registered(personal) if personal else []
    here = project.root(folder) if folder else None
    first = []
    for top in (here, personal):
        if top and (top / brain.STORE).is_dir() and not any(_same(top / brain.STORE, s) for p in known for s in p.stores):
            first.append(Place(brain._clean(project.name(top)), top, [top / brain.STORE]))
    if here:
        known.sort(key=lambda p: not _same(p.root, here))  # the sort keeps the order of the others
    return first + known


def _same(one: Path, other: Path) -> bool:
    return os.path.normcase(os.path.realpath(one)) == os.path.normcase(os.path.realpath(other))


def _node(place: Place, item: str) -> dict | None:
    """The item in the stores of a project: in its own file, else in the files that hold several."""
    for store in place.stores:
        own = store / f"{item}.yaml"
        files = [own] if own.is_file() else sorted(store.glob("*.yaml"))
        if len(files) > brain.SMALL:
            files = [f for f in files if f.stem.startswith(("wave", "work"))]
        for file in files:
            for node in brain._nodes(file, item):
                if node["id"] == item and node.get("type") in TYPES:
                    return node
    return None


def _records(root: Path, item: str) -> Iterator[Waiting]:
    for file in sorted((root / RECORDS).glob("*.yaml")):
        try:
            text = file.read_text(encoding="utf-8-sig")
            if item not in text or "pending" not in text:
                continue
            read = yaml.load(text, Loader=brain._Loader)  # noqa: S506 (a safe loader)
        except (OSError, ValueError, yaml.YAMLError, RecursionError):
            continue
        if not isinstance(read, dict) or read.get("status") != "pending":
            continue
        links, advice = read.get("links"), read.get("recommendation")
        named = links.get("items") if isinstance(links, dict) else None
        if not isinstance(named, list) or item not in named:
            continue
        ref, kind = brain._clean(read.get("id")) or brain._clean(file.stem), str(read.get("kind") or KINDS[0])
        kind = kind if kind in KINDS else KINDS[0]
        yield Waiting(ref, kind, brain._clean(read.get("title")) or ref,
                      brain._clean(advice.get("option")) if isinstance(advice, dict) else "",
                      f"brain decision answer {ref} <option>" if kind == "decision" else f"brain queue done {ref}")


def _pending(place: Place, node: dict) -> list[Waiting]:
    item, props = str(node["id"]), brain._props(node)
    found: dict[str, Waiting] = {}
    personal = brain._personal()
    for root in (place.root, personal):
        for each in _records(root, item) if root else ():
            found.setdefault(each.id, each)
    waiting = list(found.values())
    if node.get("status") in (*brain.OPEN, "pending"):  # a closed item asks for nothing more
        for prop, kind in (("open", "decision"), ("external_blocker", "action")):
            if said := brain._clean(props.get(prop)):
                waiting.append(Waiting(f"{item}:{prop}", kind, said))
    return waiting


def _linked(place: Place, node: dict) -> Linked:
    item = brain._clean(node["id"])
    return Linked(f"brain:{place.name}:{item}", place.name, item, brain._clean(node.get("title")) or item,
                  brain._clean(node.get("status")), CHOSEN, _pending(place, node))


def _parts(said: str) -> tuple[str, str]:
    """(project, item) of `brain:<project>:<item>` or of an item's id alone."""
    where, _, item = said.strip().rpartition(":")
    if not _ID.fullmatch(item) or where and not re.fullmatch(r"brain:[^:]+", where):
        raise StoreError(t("{said!r} is not an item of the Brain: give its id, such as wi-paint-door", said=said))
    return where.removeprefix("brain:"), item


def find(said: str, folder: str) -> Linked:
    """The item the person names, for a session in this folder."""
    if _off():
        raise StoreError(t("the Brain is not read while HUB_BRAIN is off"))
    name, item = _parts(said)
    for place in _places(folder):
        if (not name or place.name == name) and (node := _node(place, item)):
            return _linked(place, node)
    raise StoreError(t("no item {item} in the Brain's projects on this computer", item=item))


def of(lot: str, folder: str) -> Linked | None:
    """What a session is for: the item chosen for it, else the one the branch of its folder names. Never an error: an
    item that is gone keeps its name."""
    if lot:
        try:
            return find(lot, folder)
        except (StoreError, OSError):
            where, _, item = lot.rpartition(":")
            return Linked(lot, brain._clean(where.removeprefix("brain:")), brain._clean(item))
    if _off() or not folder:
        return None
    try:
        here = project.root(folder)
        branch = brain._branch(here)
        top = next((p for p in (here, brain._personal()) if p and (p / brain.STORE).is_dir()), None)
        named = brain._read(top, branch).branch if top and branch else None
        return replace(find(named.id, folder), chosen_by=BRANCH) if named else None
    except (StoreError, OSError):
        return None
