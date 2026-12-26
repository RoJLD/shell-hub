"""What is looked at in any command a model proposes, before a person sees it."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field

from . import danger, refused, syntax
from .messages import t
from .secrets import looks_secret


@dataclass
class Review:
    problems: list[str] = field(default_factory=list)  # why it cannot be recorded
    effects: list[str] = field(default_factory=list)   # what it seems to do: deletes, overwrites, kills
    readers: list[str] = field(default_factory=list)   # the shells that read it whole

    def notes(self, shell: str) -> list[str]:
        """What a person should know before saying yes."""
        out = [t("syntax read by {shells}, not run", shells=t(" and ").join(self.readers)) if self.readers
               else t("syntax not checked: no reader for {shell} here", shell=shell)]
        if self.effects:
            out.append(t("careful: this command {effects}", effects=danger.said(self.effects)))
        return out


def hidden(text: str) -> bool:
    """True when the text holds characters a terminal does not show as they are: escapes, bidirectional marks."""
    return any(unicodedata.category(c) in ("Cc", "Cf") and c not in "\n\t" for c in text)


def review(command: str, shell: str, about: str) -> Review:
    out = Review()
    if looks_secret(command):
        out.problems.append(t("the proposal looks like it holds a secret"))
    if hidden(command):
        out.problems.append(t("the proposal holds characters a terminal does not show"))
    if refused.same(command) in map(refused.same, refused.commands(about, shell)):
        out.problems.append(t("this proposal was already refused (--retry forgets the refusals)"))
    if not out.problems:
        out.readers, out.problems = syntax.check(command, shell)
    out.effects = danger.guess(command, shell)
    return out
