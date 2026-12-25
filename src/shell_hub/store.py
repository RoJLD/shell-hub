"""The recipe store: YAML files in a folder kept in git.

A file is a list of recipes. A recipe is an intent with one spelling per
shell:

    - id: port-listen
      intent: Voir qui écoute sur un port
      tags: [réseau, port]
      params:
        port: {default: "8080", help: Numéro du port}
      variants:
        bash: ss -ltnp | grep :{{port}}
        pwsh: Get-NetTCPConnection -LocalPort {{port}}
        cmd: netstat -ano | findstr :{{port}}
      verified: [bash]

`{{name}}` is a parameter. Anything else between braces (a PowerShell script
block, a Go template such as `{{.Names}}`) is left as written.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .secrets import looks_secret

SHELLS = ("any", "bash", "zsh", "fish", "pwsh", "cmd", "nu")

# Which spellings a shell can run, best first.
FALLBACK = {
    "bash": ("bash", "any"),
    "zsh": ("zsh", "bash", "any"),
    "fish": ("fish", "bash", "any"),
    "pwsh": ("pwsh", "any"),
    "cmd": ("cmd", "any"),
    "nu": ("nu", "any"),
}

PARAM = re.compile(r"\{\{([a-z_][a-z0-9_]*)\}\}")
ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")


class StoreError(Exception):
    """A recipe file that cannot be read or a recipe that is not valid."""


@dataclass
class Recipe:
    id: str
    intent: str
    variants: dict[str, str]
    tags: list[str] = field(default_factory=list)
    params: dict[str, dict] = field(default_factory=dict)
    verified: list[str] = field(default_factory=list)
    danger: bool = False
    notes: str = ""
    source: Path | None = None

    def variant_for(self, shell: str) -> tuple[str, str] | None:
        """The (spelling key, command) this shell runs, or None."""
        for key in FALLBACK.get(shell, (shell, "any")):
            if key in self.variants:
                return key, self.variants[key]
        return None

    def render(self, shell: str, values: dict[str, str] | None = None) -> str:
        """The command for this shell with its parameters filled in."""
        found = self.variant_for(shell)
        if found is None:
            raise StoreError(f"{self.id}: no spelling for {shell}")
        values = values or {}

        def fill(match: re.Match) -> str:
            name = match.group(1)
            if name in values:
                return values[name]
            default = (self.params.get(name) or {}).get("default")
            if default is None:
                raise StoreError(f"{self.id}: parameter {name} has no value")
            return str(default)

        return PARAM.sub(fill, found[1])

    def params_in(self, shell: str) -> list[str]:
        """Parameter names used by this shell's spelling, in order, once each."""
        found = self.variant_for(shell)
        if found is None:
            return []
        seen: list[str] = []
        for name in PARAM.findall(found[1]):
            if name not in seen:
                seen.append(name)
        return seen

    def to_dict(self) -> dict:
        out: dict = {"id": self.id, "intent": self.intent}
        if self.tags:
            out["tags"] = list(self.tags)
        if self.params:
            out["params"] = self.params
        out["variants"] = dict(self.variants)
        if self.verified:
            out["verified"] = list(self.verified)
        if self.danger:
            out["danger"] = True
        if self.notes:
            out["notes"] = self.notes
        return out


def hub_home() -> Path:
    """Where the hub keeps its files: $HUB_HOME, else ~/.hub."""
    return Path(os.environ.get("HUB_HOME") or Path.home() / ".hub")


def store_dir() -> Path:
    return hub_home() / "recipes"


def _recipe(raw: object, source: Path) -> Recipe:
    if not isinstance(raw, dict):
        raise StoreError(f"{source}: a recipe must be a mapping")
    unknown = set(raw) - {"id", "intent", "tags", "params", "variants", "verified", "danger", "notes"}
    if unknown:
        raise StoreError(f"{source}: {raw.get('id', '?')}: unknown keys {sorted(unknown)}")
    params = raw.get("params") or {}
    if not isinstance(params, dict):
        raise StoreError(f"{source}: {raw.get('id', '?')}: params must be a mapping")
    variants = raw.get("variants") or {}
    if not isinstance(variants, dict):
        raise StoreError(f"{source}: {raw.get('id', '?')}: variants must be a mapping")
    return Recipe(
        id=str(raw.get("id") or ""),
        intent=str(raw.get("intent") or ""),
        variants={str(k): str(v) for k, v in variants.items()},
        tags=[str(t) for t in raw.get("tags") or []],
        params={str(k): (v if isinstance(v, dict) else {"default": v}) for k, v in params.items()},
        verified=[str(s) for s in raw.get("verified") or []],
        danger=bool(raw.get("danger", False)),
        notes=str(raw.get("notes") or ""),
        source=source,
    )


def load_file(path: Path) -> list[Recipe]:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise StoreError(f"{path}: {exc}") from exc
    if data is None:
        return []
    if not isinstance(data, list):
        raise StoreError(f"{path}: the file must hold a list of recipes")
    return [_recipe(raw, path) for raw in data]


def load(directory: Path | None = None) -> list[Recipe]:
    """Every recipe of the store, files read in name order."""
    directory = directory or store_dir()
    recipes: list[Recipe] = []
    if not directory.is_dir():
        return recipes
    for path in sorted(directory.rglob("*.yaml")):
        recipes.extend(load_file(path))
    return recipes


def problems(recipes: list[Recipe]) -> list[str]:
    """What is wrong with these recipes, one line each; empty when valid."""
    out: list[str] = []
    seen: dict[str, Path | None] = {}
    for r in recipes:
        where = f"{r.source.name if r.source else '?'}: {r.id or '?'}"
        if not ID.match(r.id):
            out.append(f"{where}: id must be lowercase letters, digits and dashes")
        elif r.id in seen:
            out.append(f"{where}: id already used in {seen[r.id].name if seen[r.id] else '?'}")
        else:
            seen[r.id] = r.source
        if not r.intent.strip():
            out.append(f"{where}: intent is empty")
        if not r.variants:
            out.append(f"{where}: no variant")
        used: set[str] = set()
        for shell, command in r.variants.items():
            if shell not in SHELLS:
                out.append(f"{where}: unknown shell {shell}")
            if not command.strip():
                out.append(f"{where}: empty {shell} variant")
            if looks_secret(command):
                out.append(f"{where}: the {shell} variant looks like it holds a secret")
            used.update(PARAM.findall(command))
        for name in sorted(used - set(r.params)):
            out.append(f"{where}: parameter {name} is used but not declared")
        for name in sorted(set(r.params) - used):
            out.append(f"{where}: parameter {name} is declared but not used")
        for shell in r.verified:
            if shell not in FALLBACK:
                out.append(f"{where}: verified names an unknown shell {shell}")
    return out


def save_file(path: Path, recipes: list[Recipe]) -> None:
    """Write a recipe file whole. Comments in the file are not kept."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = yaml.safe_dump(
        [r.to_dict() for r in recipes], allow_unicode=True, sort_keys=False, width=100
    )
    path.write_text(text, encoding="utf-8", newline="\n")
