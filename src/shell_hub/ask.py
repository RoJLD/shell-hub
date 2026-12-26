"""Ask a language model for a new recipe: from what a person wants to do, to one spelling per shell.

The model answers in JSON. Nothing in the answer is trusted: each spelling is checked by itself and left out when
it is wrong, and the recipe is never marked verified.
"""

from __future__ import annotations

import json
import re
from collections import Counter

from . import refused
from .messages import t
from .proposal import Review, review
from .search import norm, score
from .store import ID, PARAM, SHELLS, Recipe, StoreError, problems
from .translate import NONE, SHELL_NAMES, clean, refused_text

_NAME = re.compile(r"[a-z_][a-z0-9_]*")


def about(intent: str) -> str:
    """The name refusals are kept under."""
    return "ask: " + " ".join(norm(intent).split())


def build_prompt(intent: str, shells: list[str]) -> str:
    wanted = "\n".join(f'- "{s}": {SHELL_NAMES.get(s, s)}' for s in shells)
    turned_down = refused_text([c for s in shells for c in refused.commands(about(intent), s)])
    return (
        "Write a shell command recipe: one command per shell for the same goal.\n\n"
        f"Goal, in the person's words: {intent}\n\n"
        f"Shells:\n{wanted}\n\n"
        "Answer with one JSON object and nothing else, with these keys:\n"
        '- "id": two or three English words, lowercase, joined by dashes\n'
        '- "tags": one to four search words, in the language of the goal\n'
        '- "params": an object, one key per value the person will want to change (a file, a port, a name): '
        'lowercase letters and underscores, each with "help" (a few words, in the language of the goal), '
        '"default" (a string, only when one is obvious) and "quote" (true for a file path or a web address)\n'
        '- "variants": an object, one command per shell above\n'
        '- "danger": true when a command deletes, overwrites or kills something\n'
        '- "notes": one short sentence when there is something to know, else an empty string\n\n'
        "In a command, a parameter is written {{name}}. Every shell uses the same parameters. Do not put quotes "
        'around a parameter that has "quote": true, they are added later. Without a parameter, "params" is {}.\n\n'
        'For example, for "count the lines of a file" in bash and cmd:\n'
        '{"id": "count-lines", "tags": ["files", "count"], "params": {"file": {"help": "File", "quote": true}}, '
        '"variants": {"bash": "wc -l {{file}}", "cmd": "find /c /v \\"\\" {{file}}"}, "danger": false, "notes": ""}\n\n'
        "A command does what the goal says and nothing more. Prefer what ships with the shell or the operating "
        "system. Leave out a shell that has no faithful way to do it. If no shell has one, or if the goal is not "
        f"a task for a shell, answer with the single word {NONE}.{turned_down}"
    )


def _object(answer: str) -> dict:
    text = clean(answer)
    if text.upper() == NONE:
        raise StoreError(t("the model found no command for this"))
    start = text.find("{")
    try:
        found, _ = json.JSONDecoder(strict=False).raw_decode(text[max(start, 0):])
    except ValueError as exc:
        raise StoreError(t("the model's answer is not the JSON that was asked for: try again, or another "
                           "translator")) from exc
    if not isinstance(found, dict):
        raise StoreError(t("the model's answer is not the JSON that was asked for: try again, or another translator"))
    return found


def _text(value: object) -> str:
    return " ".join(str(value).split()) if isinstance(value, (str, int, float)) else ""


def _id(raw: object, intent: str, taken: set[str]) -> str:
    for text in (_text(raw), intent):
        name = "-".join("-".join(re.findall(r"[a-z0-9]+", norm(text))).split("-")[:5])
        if ID.match(name):
            break
    else:
        name = "recipe"
    out, n = name, 2
    while out in taken:
        out, n = f"{name}-{n}", n + 1
    return out


def _params(raw: object, used: set[str]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for name, spec in (raw if isinstance(raw, dict) else {}).items():
        if name not in used or not _NAME.fullmatch(name):
            continue
        spec = spec if isinstance(spec, dict) else {"default": spec}
        out[name] = {}
        if _text(spec.get("default")):
            out[name]["default"] = _text(spec["default"])
        if _text(spec.get("help")):
            out[name]["help"] = _text(spec["help"])
        if spec.get("quote") is True:
            out[name]["quote"] = True
    for name in sorted(used - set(out)):
        out[name] = {}
    return out


def read_answer(answer: str, intent: str, shells: list[str],
                taken: set[str]) -> tuple[Recipe, dict[str, Review], list[str]]:
    """(the recipe, what was seen in each spelling, why some spellings were left out)."""
    raw = _object(answer)
    given = raw.get("variants")
    given = given if isinstance(given, dict) else {}
    variants: dict[str, str] = {}
    seen: dict[str, Review] = {}
    left_out: list[str] = []
    for shell in shells:
        command = given.get(shell)
        if not isinstance(command, str) or not command.strip() or command.strip().upper() == NONE:
            left_out.append(t("{shell}: no spelling proposed", shell=shell))
            continue
        command = command.strip()
        found = review(command, shell, about(intent))
        if found.problems:
            left_out.append(f"{shell}: {'; '.join(found.problems)}: {command}")
            continue
        variants[shell], seen[shell] = command, found
    # One set of parameters for the whole recipe: the one most spellings use, the first on a tie.
    used = {shell: frozenset(PARAM.findall(command)) for shell, command in variants.items()}
    common = Counter(used.values()).most_common(1)[0][0] if used else frozenset()
    for shell in [s for s, names in used.items() if names != common]:
        left_out.append(t("{shell}: its parameters are not those of the other spellings: {command}", shell=shell,
                          command=variants.pop(shell)))
        del seen[shell]
    if not variants:
        raise StoreError(t("no usable spelling: {reasons}", reasons="; ".join(left_out)))
    tags = raw.get("tags")
    recipe = Recipe(
        id=_id(raw.get("id"), intent, taken),
        intent=intent,
        variants=variants,
        tags=[tag for tag in map(_text, tags if isinstance(tags, list) else []) if tag][:4],
        params=_params(raw.get("params"), {p for c in variants.values() for p in PARAM.findall(c)}),
        danger=raw.get("danger") is True or any(r.effects for r in seen.values()),
        notes=_text(raw.get("notes")),
    )
    wrong = problems([recipe])
    if wrong:
        raise StoreError("; ".join(wrong))
    return recipe, seen, left_out


def close_to(intent: str, recipes: list[Recipe]) -> list[Recipe]:
    """Recipes that share more than half of the longer words of this intent, closest first; three at most."""
    words = {w for w in re.findall(r"\w+", norm(intent)) if len(w) > 3}
    if not words:
        return []
    shared = [(sum(score(w, r) >= 2 for w in words), r) for r in recipes]
    return [r for n, r in sorted(shared, key=lambda x: -x[0]) if n * 2 > len(words)][:3]


def default_shells(current: str) -> list[str]:
    """The shell in use first, then the three that cover most machines."""
    first = "bash" if current == "zsh" else current  # zsh runs the bash spelling
    return [s for s in dict.fromkeys((first, "bash", "pwsh", "cmd")) if s in SHELLS]
