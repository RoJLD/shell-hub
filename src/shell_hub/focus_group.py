"""The commands of the task in progress in App Focus, in the picker: what clears it in the Brain's queue."""

from __future__ import annotations

from . import brain_queue, focus
from .groups import Group
from .messages import t
from .store import Recipe


def groups(shell: str, recipes: list[Recipe]) -> list[Group]:
    task = focus.current()
    if task is None or not task.project:
        return []
    left = t("paused, {count} min left", count=task.minutes_left) if task.paused else t("{count} min", count=task.minutes_left)
    found = [brain_queue.entry_of({**one, "project": task.project}) for one in task.entries if one.get("id")]
    return [Group(f"FOCUS · {task.title} · {left}", [e for e in found if e], word=task.item)]
