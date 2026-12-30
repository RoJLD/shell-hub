"""The step of the shift being played, first in the picker."""

from __future__ import annotations

from . import shift
from .errors import StoreError
from .groups import Entry, Group
from .messages import t
from .store import Recipe


def _entry(intent: str, reason: str, who: str = "", command: str = "hub shift next") -> Entry:
    from .commands.shift import advance, given

    # Its command is known only once the person said that the proof of the last one is there.
    return Entry(id="shift-next", intent=intent, variants={"any": command}, reason=reason, who=who, literal=True,
                 ask=advance, on_pick=given)


def groups(shell: str, recipes: list[Recipe]) -> list[Group]:
    if not shift.is_open():
        return []
    try:
        run = shift.current()
    except StoreError as exc:  # the sheet changed or is gone: say it, give nothing
        return [Group(t("SHIFT"), [_entry(t("The shift cannot go on"), str(exc))])]
    if run is None:
        return []
    step, count = run.current, len(run.current.commands)
    part = f" ({run.command + 1}/{count})" if count > 1 else ""
    title = f"{t('SHIFT')} · {run.shift.title} · {run.step + 1}/{len(run.shift.steps)}"
    if run.state == shift.STOPPED:
        return [Group(title, [_entry(t("Stopped at {step}", step=step.title), t("hub shift retry takes it again"), step.who)])]
    proof = t("expected: {proof}", proof=run.expected) if run.expected else ""
    intent = t("Is the proof of {step} there?", step=step.title + part) if run.given else step.title + part
    shown = run.what.text if run.what and not run.given else "hub shift next"
    return [Group(title, [_entry(intent, proof, step.who, shown)], selected=True)]
