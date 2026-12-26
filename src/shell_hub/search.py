"""Fuzzy search over recipes: accents and case ignored, every word must match."""

from __future__ import annotations

import unicodedata

from .store import Recipe


def norm(text: str) -> str:
    """Lowercase, accents removed."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).lower()


def _subsequence(needle: str, hay: str) -> bool:
    it = iter(hay)
    return all(c in it for c in needle)


def _match(token: str, text: str) -> float:
    """How well one query word matches one field, 0 to 1."""
    if not text:
        return 0.0
    words = text.replace("-", " ").replace("_", " ").split()
    if token in words:
        return 1.2
    if any(w.startswith(token) for w in words):
        return 1.0
    if token in text:
        return 0.8
    if len(token) >= 3 and any(_subsequence(token, w) for w in words):
        return 0.4
    return 0.0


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
        best = max(weight * _match(token, text) for weight, text in fields)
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
