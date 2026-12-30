"""The commands of the task in progress in App Focus, in the picker: what clears it in the Brain's queue."""

from __future__ import annotations

from . import brain_queue, focus
from .brain import _clean
from .groups import Entry, Group
from .messages import t


def _title(task: focus.Task) -> str:
    left = t("paused, {count} min left", count=task.minutes_left) if task.paused else t("{count} min", count=task.minutes_left)
    return f"FOCUS · {task.title} · {left}"


def groups(shell: str) -> list[Group]:
    task = focus.current()
    if task is None:
        return []
    entries = []
    for one in task.entries:
        found = brain_queue.command_of({**one, "project": task.project})
        if found is None:
            continue
        command, params = found
        minutes = one.get("minutes")
        entries.append(Entry(id=f"focus-{len(entries) + 1}", intent=_clean(one.get("title")) or task.title,
                             variants={"any": command}, params=params,
                             reason=t("{count} min", count=minutes) if isinstance(minutes, int) else "", who="Brain"))
    return [Group(_title(task), entries)]
