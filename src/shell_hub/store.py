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
block, a Go template such as `{{.Names}}`) is left as written. A parameter
marked `quote: true` (a path, an address) gets quotes when its value needs them.
`choices: [a, b]` lists the only values a parameter takes; `choices_from: "command"` names a command whose lines
are offered as values (see choices.py).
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

PARAM_KEYS = {"default", "help", "quote", "choices", "choices_from"}
PARAM = re.compile(r"\{\{([a-z_][a-z0-9_]*)\}\}")
ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_POSIX = ("bash", "zsh", "fish")
_ADDRESS = re.compile(r"[a-z][a-z0-9+.-]*://", re.IGNORECASE)
_PLAIN_ADDRESS = re.compile(r"[A-Za-z0-9._~:/%+@=-]+")  # an address no shell reads as anything else
_WRAPPED = re.compile(r'"[^"]*"')
_NOT_IN_ADDRESS = re.compile("[\\s\\x00-\\x1f\"'`\\\\\u2018-\u201e]+")
_CMD_VARIABLE = re.compile(r"(?=%([^%:]+)[%:])")
_CMD_NAMES = {"CD", "DATE", "TIME", "RANDOM", "ERRORLEVEL", "CMDEXTVERSION", "CMDCMDLINE", "HIGHESTNUMANODENUMBER"}


def _family(shell: str) -> str:
    return "posix" if shell in _POSIX else shell if shell == "pwsh" else "cmd"


# What each family reads as more than one plain word. A comma makes a list outside POSIX shells; inside them
# `*.{a,b}` is wanted, and a backslash is lost. PowerShell takes the typographic quotes for quotes.
_SPLITS = {
    "posix": re.compile(r"[\s&|;()<>'`\\]|^#"),
    "pwsh": re.compile("[\\s&|;()<>'`,{}\u2018-\u201e]|^[#@]"),
    "cmd": re.compile(r"[\s&|;()<>',`]"),
}
# What shows that the person already wrote the value for the shell: quotes, escapes, an expression.
_AS_TYPED = {
    # `\[`, `\#`, `\*` are escapes in a POSIX path, and only a separator and a name after a drive or a server.
    "posix": re.compile(r"""["]|(^|[/=])'[^']*'($|[/\s*?\[{.])|\\[\s&|;()<>'`]|`[^`]*`|^[<>]\(.*\)$"""
                        r"""|^(?![A-Za-z]:\\|\\\\).*\\[\[\]{}*?#!=~$]"""),
    # `(Get-Item x).FullName` is an expression, `(copie 1).txt` is a file.
    "pwsh": re.compile(r"""["]|^'.*'$|`[\s&|;()<>',`]|^@?\(.*\)$|[\\/]'[^']*'($|[\\/])"""
                       r"""|^\(((Get|Join|Resolve|Split)-\w+|\$\w).*\)\.\w+$""", re.IGNORECASE),
    "cmd": re.compile(r"""["]|\^[&|<>()^]"""),
}


def _inside_quotes(before: str, shell: str) -> bool:
    """True when the text before a parameter leaves a quote open."""
    quote = ""
    for char in before:
        if quote:
            quote = "" if char == quote else quote
        elif char == '"' or (char == "'" and _family(shell) != "cmd"):
            quote = char
    return bool(quote)


def _encode(match: re.Match) -> str:
    return "".join(f"%{byte:02X}" for byte in match.group(0).encode("utf-8", "replace"))


def _quoted_address(value: str, shell: str) -> str:
    r"""An address as plain text: it is often pasted from elsewhere, so nothing in it may reach the shell.

    What could close a quote in one shell or another (quotes, backslash, backtick, space) has no place in an address:
    it is percent-encoded, so one pair of quotes is enough everywhere. The escapes a person typed before a special
    character (`\&`, `^&`) are taken off first: the quotes do their work.
    """
    if shell in _POSIX:
        value = re.sub(r"\\([&|;()<>?*$#=!{}\[\]])", r"\1", value)
    elif shell == "cmd":
        value = re.sub(r"\^([&|<>()^])", r"\1", value)
    value = _NOT_IN_ADDRESS.sub(_encode, value)
    if shell == "cmd":
        # Nothing keeps cmd from replacing %NAME%, quotes included; looked for in the text cmd will read.
        known = {name.upper() for name in os.environ} | _CMD_NAMES
        for name in _CMD_VARIABLE.findall(value):
            if name.upper() in known:
                raise StoreError(f"cmd would replace %{name}% in this address: use another shell")
    if _PLAIN_ADDRESS.fullmatch(value):
        return value
    quote = "'" if shell in _POSIX or shell == "pwsh" else '"'
    return quote + value + quote


def quoted(value: str, shell: str) -> str:
    """One path or address as one word for this shell.

    Unchanged when it is already one word, or when it already holds the shell's own quotes, escapes or expression.
    A path gets double quotes, so that `$HOME` or `$env:TEMP` keeps its meaning, and loses the backslash that
    ends it, which would escape the closing quote. An address is always plain text: a `$` or a quote in it is part
    of the address.
    """
    family = _family(shell)
    if _ADDRESS.match(value):
        return _quoted_address(value, shell)
    if _AS_TYPED[family].search(value) or not _SPLITS[family].search(value):
        return value
    shorter = value.rstrip("\\")
    if shorter and not shorter.endswith(":"):  # C:\ keeps its backslash: without it, it is another folder
        value = shorter
    if family == "posix":
        home = "~/" if value.startswith("~/") else ""
        rest = value[len(home):].replace("`", "\\`")
        if re.match(r"\\\\[^\\]", rest):  # \\server\share: between double quotes a pair of backslashes is one
            rest = "\\\\" + rest
        if (len(rest) - len(rest.rstrip("\\"))) % 2:
            rest += "\\"
        return f'{home}"{rest}"'
    if family == "pwsh":
        value = re.sub("([`\u201c-\u201e])", r"`\1", value)
    return f'"{value}"'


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
            spec = self.params.get(name) or {}
            value = values.get(name, spec.get("default"))
            if value is None:
                raise StoreError(f"{self.id}: parameter {name} has no value")
            value = str(value)
            fixed = self.fixed_choices(name)
            if fixed and value not in fixed:
                raise StoreError(f"{self.id}: parameter {name} takes one of: {', '.join(fixed)}")
            if not spec.get("quote"):
                return value
            if _inside_quotes(match.string[:match.start()], shell):
                return value[1:-1] if _WRAPPED.fullmatch(value) else value
            return quoted(value, shell)

        return PARAM.sub(fill, found[1])

    def fixed_choices(self, name: str) -> list[str]:
        """The only values this parameter takes; empty when it takes any."""
        found = (self.params.get(name) or {}).get("choices")
        return [str(c) for c in found] if isinstance(found, list) else []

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


def _param_problems(name: str, spec: dict) -> list[str]:
    """What is wrong with the description of one parameter."""
    out = [f"parameter {name}: unknown key {key}" for key in sorted(str(k) for k in set(spec) - PARAM_KEYS)]
    if "choices" in spec and "choices_from" in spec:
        out.append(f"parameter {name}: choices and choices_from exclude each other")
    if "choices" in spec:
        fixed = spec["choices"]
        if not isinstance(fixed, list) or not fixed:
            out.append(f"parameter {name}: choices must be a list of values")
        elif not all(isinstance(c, (str, int, float)) and not isinstance(c, bool) for c in fixed):
            # YAML reads yes, no, on and off as true or false
            out.append(f"parameter {name}: write each choice as text, between quotes for words such as yes or no")
        elif spec.get("default") is not None and str(spec["default"]) not in [str(c) for c in fixed]:
            out.append(f"parameter {name}: the default is not one of the choices")
    if "choices_from" in spec:
        command = spec["choices_from"]
        if not isinstance(command, str) or not command.strip() or len(command.splitlines()) > 1:
            out.append(f"parameter {name}: choices_from must be a command on one line")
        elif looks_secret(command):
            out.append(f"parameter {name}: choices_from looks like it holds a secret")
    return out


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
        for name, spec in r.params.items():
            out.extend(f"{where}: {line}" for line in _param_problems(name, spec))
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
