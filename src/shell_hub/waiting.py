"""The group « waiting for you » of Ctrl+G: what the agents propose, then what the Brain's queue holds."""

from __future__ import annotations

import time

from . import brain_queue, danger, proposals
from .groups import Entry, Group
from .messages import t
from .proposals import Proposal
from .store import Recipe

keep_fresh = brain_queue.keep_fresh


def ago(seconds: float) -> str:
    minutes = max(0, int(seconds // 60))
    if minutes < 60:
        return t("{count} min", count=minutes)
    if minutes < 48 * 60:
        return t("{count} h", count=minutes // 60)
    return t("{count} days", count=minutes // (24 * 60))


def _same_family(one: str, other: str) -> bool:
    posix = ("bash", "zsh")
    return one == other or one in posix and other in posix


def proposed(proposal: Proposal, shell: str) -> Entry:
    note = "" if _same_family(proposal.shell, shell) else \
        t("written for {shell}: read it before running it here", shell=proposal.shell)
    return Entry(id=f"proposal:{proposal.id}", intent=proposal.command, variants={"any": proposal.command},
                 tags=["waits", "attend"], danger=bool(danger.guess(proposal.command, proposal.shell)),
                 who=proposal.by, reason=f"« {proposal.why} »", note=note, folder=proposal.folder, literal=True,
                 on_pick=lambda: _settle(proposal, proposals.PLACED),
                 on_refuse=lambda: _settle(proposal, proposals.REFUSED))


def _settle(proposal: Proposal, state: str) -> None:
    proposals.settle(proposal.id, state)


def entries(shell: str) -> list[Entry]:
    """The proposals, then the commands of the queue; last, those that only say a thing was done."""
    queue = [e for raw in brain_queue.read()[0] if (e := brain_queue.entry_of(raw))]
    queue.sort(key=lambda e: brain_queue.only_marks(e.variants["any"]))  # the sort keeps the Brain's order
    return [proposed(p, shell) for p in proposals.waiting()] + queue


def groups(shell: str, recipes: list[Recipe]) -> list[Group]:
    at = brain_queue.read()[1]
    title = t("WAITING FOR YOU")
    if at and time.time() - at > 3600:  # else it is recent enough not to be a question
        title += " · " + t("queue read {ago} ago", ago=ago(time.time() - at))
    return [Group(title, list(entries(shell)), word=t("waits"))]
