"""Fuzzy search over recipes: accents and case ignored, every word must match."""

from __future__ import annotations

import unicodedata

from . import synonyms
from .store import Recipe


def norm(text: str) -> str:
    """Lowercase, accents removed."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).lower()


def _subsequence(needle: str, hay: str) -> bool:
    it = iter(hay)
    return all(c in it for c in needle)


def _near(a: str, b: str, most: int) -> bool:
    """True when `a` becomes `b` in at most `most` edits: a letter added, dropped, changed, or two swapped."""
    if abs(len(a) - len(b)) > most:
        return False
    rows = [list(range(len(b) + 1))]
    for i, ca in enumerate(a, 1):
        row = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            row[j] = min(rows[i - 1][j] + 1, row[j - 1] + 1, rows[i - 1][j - 1] + (ca != cb))
            if i > 1 and j > 1 and ca == b[j - 2] and a[i - 2] == cb:
                row[j] = min(row[j], rows[i - 2][j - 2] + 1)
        rows.append(row)
    return rows[-1][-1] <= most


def _typo(token: str, words: list[str]) -> bool:
    """A word of four letters or more forgives one slip, of eight or more two; the first letter must be right."""
    if len(token) < 4:
        return False
    most = 2 if len(token) >= 8 else 1
    return any(w[:1] == token[:1] and len(w) >= 4 and _near(token, w, most) for w in words)


def _match(token: str, text: str) -> float:
    """How well one query word matches one field, 0 to 1.2."""
    if not text:
        return 0.0
    words = text.replace("-", " ").replace("_", " ").split()
    if token in words:
        return 1.2
    if any(w.startswith(token) for w in words):
        return 1.0
    if token in text:
        return 0.8
    if _typo(token, words):
        return 0.5
    if len(token) >= 3 and any(_subsequence(token, w) for w in words):
        return 0.4
    return 0.0


def _match_meaning(token: str, text: str) -> float:
    """The word itself, or a word that means the same for seven tenths of what it would score."""
    own = _match(token, text)
    if own >= 1.0 or not text:
        return own
    words = set(text.replace("-", " ").replace("_", " ").split())
    return max(own, 0.7 * 1.2) if synonyms.of(token) & words else own


def score(query: str, recipe: Recipe, shell: str | None = None) -> float:
    """0 when a query word matches nothing; higher is better."""
    tokens = norm(query).split()
    if not tokens:
        return 1.0
    commands = recipe.variants.values()
    if shell:
        found = recipe.variant_for(shell)
        commands = [found[1]] if found else []
    fields = (
        (3.0, norm(recipe.intent)),
        (3.0, norm(recipe.id)),
        (3.0, norm(" ".join(recipe.aliases))),
        (2.0, norm(" ".join(recipe.tags))),
        (1.0, norm(" ".join(commands))),
    )
    total = 0.0
    for token in tokens:
        best = max(weight * _match_meaning(token, text) for weight, text in fields)
        if best == 0:
            return 0.0
        total += best
    return total


def rank(query: str, recipes: list[Recipe], shell: str | None = None,
         usage: dict[str, int] | None = None) -> list[Recipe]:
    """Recipes that match, best first; ties go to the most used, then the id."""
    usage = usage or {}
    scored = [(score(query, r, shell), r) for r in recipes]
    kept = [(s, r) for s, r in scored if s > 0]
    kept.sort(key=lambda sr: (-sr[0], -usage.get(sr[1].id, 0), sr[1].id))
    return [r for _, r in kept]
