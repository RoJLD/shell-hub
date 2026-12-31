"""The recipe stores: folders of YAML files, read together.

Four kinds of store, the first that knows an id wins:

1. project: `.hub/` in the git repo of the current folder, once the person trusts it (see project.py);
2. personal: `~/.hub/recipes`;
3. team: each folder of `~/.hub/team/` (a clone, for example), then the folders of $HUB_TEAM_STORES;
4. seeds: read from the installed package, so that an upgrade brings them.

The hub writes to the first two only.

What a person says about a recipe of a team or of the seeds (seen working here, not wanted) goes to
`~/.hub/marks.yaml`, with their favourites, wherever these come from; changing such a recipe makes a personal copy of it.

A file holds a format number and a list of recipes. A recipe is an intent with one spelling per shell:

    format: 2
    recipes:
    - id: port-listen
      intent: Voir qui écoute sur un port
      tags: [réseau, port]
      aliases: [who-listens]
      see_also: [kill-pid]
      needs: {bash: ss}
      params:
        port: {default: "8080", help: Numéro du port}
      variants:
        bash: ss -ltnp | grep :{{port}}
        bash@macos: lsof -nP -iTCP:{{port}} -sTCP:LISTEN
        pwsh: Get-NetTCPConnection -LocalPort {{port}}
        cmd: netstat -ano | findstr :{{port}}
      verified: [bash]

A spelling written as a list is a script, one command per step (see steps.py). A file that holds one is written in
format 3, the others stay in format 2, that an older hub reads.

A bare list is format 1, still read; a file is written in the current format the next time the hub changes it.
`bash@macos` is the spelling of bash on one system (linux, macos, windows); left empty, the recipe has none there.
`needs` names the programs a recipe calls, for every shell or by spelling.

`{{name}}` is a parameter. Anything else between braces (a PowerShell script
block, a Go template such as `{{.Names}}`) is left as written. A parameter
marked `quote: true` (a path, an address) gets quotes when its value needs them.
`choices: [a, b]` lists the only values a parameter takes; `choices_from: "command"` names a command whose lines
are offered as values (see choices.py).
"""

from __future__ import annotations

import difflib
import os
import re
import shutil
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache
from importlib import resources
from pathlib import Path

import yaml

from . import project, steps
from .errors import StoreError as StoreError
from .home import hub_home as hub_home
from .messages import t
from .secrets import looks_secret

FORMAT = 3  # the newest format this version reads, written when a file holds a script
PLAIN_FORMAT = 2  # written when it holds none

_Loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)  # the C one is ten times faster, when PyYAML has it

PROJECT = "project:"  # how the name of a project's store starts

SYSTEMS = ("linux", "macos", "windows")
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


def current_system() -> str:
    """linux, macos or windows; $HUB_SYSTEM decides when it is set."""
    forced = os.environ.get("HUB_SYSTEM")
    if forced in SYSTEMS:
        return forced
    return {"win32": "windows", "cygwin": "windows", "darwin": "macos"}.get(sys.platform, "linux")


def _family(shell: str) -> str:
    return "posix" if shell in _POSIX else shell if shell in ("pwsh", "nu") else "cmd"


# What each family reads as more than one plain word. A comma makes a list outside POSIX shells; inside them
# `*.{a,b}` is wanted, and a backslash is lost. PowerShell takes the typographic quotes for quotes.
_SPLITS = {
    "posix": re.compile(r"[\s&|;()<>'`\\]|^#"),
    "pwsh": re.compile("[\\s&|;()<>'`,{}\u2018-\u201e]|^[#@]"),
    "cmd": re.compile(r"[\s&|;()<>',`]"),
    "nu": re.compile(r"[\s&|;()<>'`,{}\[\]]|^[#$^]"),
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
    "nu": re.compile(r"""["]|^'[^']*'$|^`[^`]*`$|^\$|^\(.*\)$"""),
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
                raise StoreError(t("cmd would replace %{name}% in this address: use another shell", name=name))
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
    if family == "nu":  # between single quotes nothing is replaced; between double quotes a backslash escapes
        if "'" not in value:
            return f"'{value}'"
        return '"' + value.replace("\\", "\\\\") + '"'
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
    aliases: list[str] = field(default_factory=list)
    see_also: list[str] = field(default_factory=list)
    needs: dict[str, list[str]] = field(default_factory=dict)  # spelling key -> programs; "" for every spelling
    store: str = ""  # project:<name>, personal, team:<name> or seeds
    hides: list[str] = field(default_factory=list)  # the stores whose recipe of the same id this one replaces
    steps: dict[str, list[str]] = field(default_factory=dict)  # spelling key -> steps, for a spelling that is a script
    favourite: bool = False  # pinned at the top of the picker

    @property
    def of_project(self) -> bool:
        return self.store.startswith(PROJECT)

    @property
    def writable(self) -> bool:
        """True when a change goes in the file it comes from, not in a personal copy."""
        return self.store == "personal" or self.of_project

    @property
    def mark_key(self) -> str:
        """Its name in marks.yaml. Many projects have a `test` or a `build`: theirs carry the project's name."""
        return f"{self.store}/{self.id}" if self.of_project else self.id

    def variant_for(self, shell: str, system: str | None = None) -> tuple[str, str] | None:
        """The (spelling key, command) this shell runs on this system (default: the current one), or None."""
        system = current_system() if system is None else system
        for base in FALLBACK.get(shell, (shell, "any")):
            for key in (f"{base}@{system}", base):
                if key in self.variants:
                    command = self.variants[key]
                    return (key, command) if command.strip() else None
        return None

    def mark_for(self, shell: str, system: str | None = None) -> str | None:
        """What `verified` holds once this shell's spelling was seen working: bash, or bash@macos when the
        spelling is that system's own."""
        system = current_system() if system is None else system
        found = self.variant_for(shell, system)
        if found is None:
            return None
        return f"{shell}@{system}" if "@" in found[0] else shell

    def is_verified(self, shell: str, system: str | None = None) -> bool:
        return self.mark_for(shell, system) in self.verified

    def tools_for(self, shell: str) -> list[str]:
        """The programs this shell's spelling needs."""
        found = self.variant_for(shell)
        if found is None:
            return []
        own = self.needs.get(found[0], self.needs.get(found[0].partition("@")[0], []))
        return list(dict.fromkeys([*self.needs.get("", []), *own]))

    def missing_tools(self, shell: str) -> list[str]:
        """The programs this shell's spelling needs and this machine does not have."""
        return [tool for tool in self.tools_for(shell) if not _installed(tool, os.environ.get("PATH", ""))]

    def render(self, shell: str, values: dict[str, str] | None = None) -> str:
        """The command for this shell with its parameters filled in."""
        found = self.variant_for(shell)
        if found is None:
            raise StoreError(t("{id}: no spelling for {shell}", id=self.id, shell=shell))
        values = values or {}

        def fill(match: re.Match) -> str:
            name = match.group(1)
            spec = self.params.get(name) or {}
            value = values.get(name, spec.get("default"))
            if value is None:
                raise StoreError(t("{id}: parameter {name} has no value", id=self.id, name=name))
            value = str(value)
            fixed = self.fixed_choices(name)
            if fixed and value not in fixed:
                raise StoreError(t("{id}: parameter {name} takes one of: {values}", id=self.id, name=name,
                                   values=', '.join(fixed)))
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

    def _is_script(self, key: str) -> bool:
        """False too for a spelling that was replaced after it was read."""
        return bool(self.steps.get(key)) and steps.join(self.steps[key], key) == self.variants.get(key)

    @property
    def is_script(self) -> bool:
        return any(self._is_script(key) for key in self.variants)

    def steps_for(self, shell: str) -> list[str]:
        """The steps this shell runs, with their parameters to fill in; empty when its spelling is not a script."""
        found = self.variant_for(shell)
        return list(self.steps[found[0]]) if found and self._is_script(found[0]) else []

    def preview(self, shell: str) -> str:
        """This shell's command on one line, for a list."""
        found = self.variant_for(shell)
        parts = self.steps_for(shell) or [found[1] if found else ""]
        return " → ".join(" ⏎ ".join(part.splitlines()) for part in parts)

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
        for key in ("aliases", "tags", "see_also"):
            if getattr(self, key):
                out[key] = list(getattr(self, key))
        if self.needs:
            out["needs"] = list(self.needs[""]) if set(self.needs) == {""} else {
                k: list(v) for k, v in self.needs.items()}
        if self.params:
            out["params"] = self.params
        out["variants"] = {key: list(self.steps[key]) if self._is_script(key) else command
                           for key, command in self.variants.items()}
        if self.verified:
            out["verified"] = list(self.verified)
        if self.danger:
            out["danger"] = True
        if self.notes:
            out["notes"] = self.notes
        return out


def store_dir() -> Path:
    """The personal store."""
    return hub_home() / "recipes"


def seeds_dir() -> Path:
    return Path(str(resources.files("shell_hub").joinpath("seeds")))


def stores() -> list[tuple[str, Path]]:
    """(name, folder) of every store that exists, the one that wins first."""
    current = project.trusted_store()
    found = [current] if current else []
    found.append(("personal", store_dir()))
    team = hub_home() / "team"
    folders = sorted(p for p in team.iterdir() if p.is_dir()) if team.is_dir() else []
    folders += [Path(p).expanduser() for p in os.environ.get("HUB_TEAM_STORES", "").split(os.pathsep) if p.strip()]
    for folder in folders:
        inner = folder / "recipes"  # a clone may hold more than recipes
        found.append((f"team:{folder.name}", inner if inner.is_dir() else folder))
    found.append(("seeds", seeds_dir()))
    return [(name, path) for name, path in found if path.is_dir()]


@lru_cache(maxsize=None)
def _installed(tool: str, path: str) -> bool:
    return shutil.which(tool, path=path) is not None


def usable(recipes: list[Recipe], shell: str) -> tuple[list[Recipe], list[Recipe]]:
    """(recipes this shell can run on this machine, recipes it could run if a program were installed)."""
    runs = [r for r in recipes if r.variant_for(shell)]
    lacking = [r for r in runs if r.missing_tools(shell)]
    return [r for r in runs if r not in lacking], lacking


def lookup(recipes: list[Recipe], name: str) -> Recipe:
    """The recipe with this id, else the one with this alias."""
    for r in recipes:
        if r.id == name:
            return r
    for r in recipes:
        if name in r.aliases:
            return r
    names = sorted({n for r in recipes for n in (r.id, *r.aliases)})
    close = [n for n in names if name and (n.startswith(name) or name in n.split("-"))]
    close += [n for n in difflib.get_close_matches(name, names, 3, 0.7) if n not in close]
    raise StoreError(t("no recipe with id {name}", name=name)
                     + (t(". Close to it: {names}", names=", ".join(close[:4])) if close else ""))


def _names(raw: object) -> list[str]:
    return [str(n) for n in raw] if isinstance(raw, list) else [str(raw)] if raw else []


def _steps(raw: list, who: str) -> list[str]:
    """The steps of a script. One that YAML read as something else than text would not run as it was written."""
    for step in raw:
        if not isinstance(step, str) or not step.strip():
            raise StoreError(t("{who}: a step must be a command, between quotes when it holds `: `: {step}", who=who,
                               step=step))
    return [step.strip("\n") for step in raw]


def _recipe(raw: object, source: Path | None) -> Recipe:
    if not isinstance(raw, dict):
        raise StoreError(t("{source}: a recipe must be a mapping", source=source))
    who = f"{source}: {raw.get('id', '?')}"
    unknown = {str(k) for k in raw} - {"id", "intent", "aliases", "tags", "see_also", "needs", "params", "variants",
                                       "verified", "danger", "notes"}
    if unknown:
        raise StoreError(t("{who}: unknown keys {keys}", who=who, keys=sorted(unknown)))
    params = raw.get("params") or {}
    if not isinstance(params, dict):
        raise StoreError(t("{who}: params must be a mapping", who=who))
    variants = raw.get("variants") or {}
    if not isinstance(variants, dict):
        raise StoreError(t("{who}: variants must be a mapping", who=who))
    lists = {str(k): _steps(v, who) for k, v in variants.items() if isinstance(v, list)}
    needs = raw.get("needs") or {}
    return Recipe(
        id=str(raw.get("id") or ""),
        intent=str(raw.get("intent") or ""),
        variants={str(k): steps.join(lists[str(k)], str(k)) if str(k) in lists else "" if v is None else str(v)
                  for k, v in variants.items()},
        steps=lists,
        aliases=_names(raw.get("aliases")),
        tags=_names(raw.get("tags")),
        see_also=_names(raw.get("see_also")),
        needs={str(k): _names(v) for k, v in needs.items()} if isinstance(needs, dict) else {"": _names(needs)},
        params={str(k): (v if isinstance(v, dict) else {"default": v}) for k, v in params.items()},
        verified=_names(raw.get("verified")),
        danger=bool(raw.get("danger", False)),
        notes=str(raw.get("notes") or ""),
        source=source,
    )


# What turns the recipes of one format into the next one's. Format 2 only added the number and optional keys, format 3
# the scripts, so there is nothing to rewrite; the next format puts its own function here and old files follow by themselves.
_MIGRATIONS: dict[int, Callable[[list], list]] = {1: lambda recipes: recipes, 2: lambda recipes: recipes}


def parse(text: str, source: Path | None = None) -> list[Recipe]:
    """The recipes of a file's text, whatever format it was written in."""
    try:
        data = yaml.load(text, Loader=_Loader)
    except yaml.YAMLError as exc:
        raise StoreError(f"{source}: {exc}") from exc
    if data is None:
        return []
    written = 1
    if isinstance(data, dict) and "format" in data:
        unknown = {str(k) for k in data} - {"format", "recipes"}
        written, data = data["format"], data.get("recipes") or []
        if not isinstance(written, int) or isinstance(written, bool) or written < 1:
            raise StoreError(t("{source}: format must be a whole number", source=source))
        if written > FORMAT:
            raise StoreError(t("{source}: written by a newer hub (format {written}, this one reads up to {format}): "
                               "update hub", source=source, written=written, format=FORMAT))
        if unknown:
            raise StoreError(t("{source}: unknown keys {keys}", source=source, keys=sorted(unknown)))
    if not isinstance(data, list):
        raise StoreError(t("{source}: the file must hold a list of recipes", source=source))
    for step in range(written, FORMAT):
        data = _MIGRATIONS[step](data)
    return [_recipe(raw, source) for raw in data]


def read_text(path: Path) -> str:
    """The text of a UTF-8 file, with or without the mark some Windows editors put first."""
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        # `>` and Set-Content in Windows PowerShell 5.1 write UTF-16 or the local code page
        raise StoreError(t("{path}: not a UTF-8 file: save it again as UTF-8", path=path)) from exc
    except OSError as exc:
        raise StoreError(f"{path}: {exc}") from exc


def load_file(path: Path) -> list[Recipe]:
    return parse(read_text(path), path)


def files(directory: Path) -> list[Path]:
    """The recipe files of a folder in name order; hidden folders (.git, .github) hold none."""
    return [p for p in sorted(directory.rglob("*.yaml"))
            if not any(part.startswith(".") for part in p.relative_to(directory).parts)]


def _marks_path() -> Path:
    return hub_home() / "marks.yaml"


def _read_marks_file() -> tuple[dict[str, dict], list[str], list[str]]:
    path = _marks_path()
    if not path.is_file():
        return {}, [], []
    try:
        data = yaml.load(read_text(path), Loader=_Loader) or {}
        verified = {str(k): dict(v) for k, v in (data.get("verified") or {}).items()}
        return verified, [str(i) for i in data.get("hidden") or []], [str(i) for i in data.get("favourites") or []]
    except (yaml.YAMLError, AttributeError, TypeError, ValueError) as exc:
        raise StoreError(f"{path}: {exc}") from exc


def read_marks() -> tuple[dict[str, dict], list[str]]:
    """(id -> {shell: the command seen working, or False}, ids not wanted), for recipes of the other stores.

    The command is kept so that a mark falls by itself the day an upgrade changes the spelling.
    """
    return _read_marks_file()[:2]


def read_favourites() -> list[str]:
    """The `mark_key` of each favourite, the first pinned first."""
    return _read_marks_file()[2]


def write_marks(verified: dict[str, dict], hidden: list[str], favourites: list[str] | None = None) -> None:
    """Without `favourites`, those of the file stay."""
    kept = read_favourites() if favourites is None else favourites
    data = {"verified": {k: v for k, v in sorted(verified.items()) if v}, "hidden": sorted(set(hidden)),
            "favourites": list(dict.fromkeys(kept))}
    _write(_marks_path(), _dump({k: v for k, v in data.items() if v}))


def _apply_marks(recipe: Recipe, marks: dict) -> None:
    for mark, command in marks.items():
        shell, _, system = str(mark).partition("@")
        if command is False:
            recipe.verified = [v for v in recipe.verified if v != mark]
        elif mark not in recipe.verified and recipe.variant_for(shell, system) in [
                (key, command) for key in recipe.variants]:
            recipe.verified.append(mark)


def load(directory: Path | None = None, hidden: bool = False, broken: list[str] | None = None) -> list[Recipe]:
    """Every recipe of a folder; without one, of every store, each id once, from the store that wins.

    A team or project file that cannot be read is left out rather than stopping everything: it is reported on stderr,
    or added to `broken` when a list is given. `hidden` also returns the recipes the person set aside with `hub rm`.
    """
    if directory is not None:
        return [r for path in files(directory) for r in load_file(path)] if directory.is_dir() else []
    verified, unwanted, favourites = _read_marks_file()
    winners: dict[str, Recipe] = {}
    recipes: list[Recipe] = []
    for name, folder in stores():
        batch: list[Recipe] = []
        for path in files(folder):
            try:
                batch.extend(load_file(path))
            except StoreError as exc:
                if name in ("personal", "seeds"):
                    raise
                if broken is None:
                    print(t("hub: left out, {exc}", exc=exc), file=sys.stderr)
                else:
                    broken.append(str(exc))
        kept = []
        for r in batch:
            r.store = name
            r.favourite = r.mark_key in favourites
            if r.id in winners:
                if name not in winners[r.id].hides:
                    winners[r.id].hides.append(name)
                continue
            if name != "personal":
                if r.id in unwanted and not hidden and not r.of_project:
                    continue
                _apply_marks(r, verified.get(r.mark_key, {}))
            kept.append(r)
        # after the whole store is read: an id used twice in one store is a mistake for `problems` to report
        for r in kept:
            winners.setdefault(r.id, r)
        recipes.extend(kept)
    return recipes


def _param_problems(name: str, spec: dict) -> list[str]:
    """What is wrong with the description of one parameter."""
    out = [t("parameter {name}: unknown key {key}", name=name, key=key) for key in sorted(str(k) for k in set(spec) - PARAM_KEYS)]
    if "choices" in spec and "choices_from" in spec:
        out.append(t("parameter {name}: choices and choices_from exclude each other", name=name))
    if "choices" in spec:
        fixed = spec["choices"]
        if not isinstance(fixed, list) or not fixed:
            out.append(t("parameter {name}: choices must be a list of values", name=name))
        elif not all(isinstance(c, (str, int, float)) and not isinstance(c, bool) for c in fixed):
            # YAML reads yes, no, on and off as true or false
            out.append(t("parameter {name}: write each choice as text, between quotes for words such as yes or no",
                         name=name))
        elif spec.get("default") is not None and str(spec["default"]) not in [str(c) for c in fixed]:
            out.append(t("parameter {name}: the default is not one of the choices", name=name))
    if "choices_from" in spec:
        command = spec["choices_from"]
        if not isinstance(command, str) or not command.strip() or len(command.splitlines()) > 1:
            out.append(t("parameter {name}: choices_from must be a command on one line", name=name))
        elif looks_secret(command):
            out.append(t("parameter {name}: choices_from looks like it holds a secret", name=name))
    return out


def new_problems(before: list[Recipe], after: list[Recipe]) -> list[str]:
    """The problems a change brings; those that were already there do not stand in its way."""
    known = problems(before)
    return [line for line in problems(after) if line not in known]


def problems(recipes: list[Recipe]) -> list[str]:
    """What is wrong with these recipes, one line each; empty when valid."""
    out: list[str] = []
    seen: dict[str, Path | None] = {}
    ids = {r.id for r in recipes}
    aliases: dict[str, str] = {}
    for r in recipes:
        where = f"{r.source.name if r.source else '?'}: {r.id or '?'}"
        if not ID.match(r.id):
            out.append(t("{where}: id must be lowercase letters, digits and dashes", where=where))
        elif r.id in seen:
            out.append(t("{where}: id already used in {file}", where=where,
                         file=seen[r.id].name if seen[r.id] else '?'))
        else:
            seen[r.id] = r.source
        if not r.intent.strip():
            out.append(t("{where}: intent is empty", where=where))
        for alias in r.aliases:
            if not ID.match(alias):
                out.append(t("{where}: alias {alias} must be lowercase letters, digits and dashes", where=where,
                             alias=alias))
            elif alias in ids:
                out.append(t("{where}: alias {alias} is the id of a recipe", where=where, alias=alias))
            elif aliases.setdefault(alias, r.id) != r.id:
                out.append(t("{where}: alias {alias} already used by {other}", where=where, alias=alias,
                             other=aliases[alias]))
        if not any(command.strip() for command in r.variants.values()):
            out.append(t("{where}: no variant", where=where))
        for key, tools in r.needs.items():
            if key and key not in r.variants:
                out.append(t("{where}: needs names {key}, which has no variant", where=where, key=key))
            for tool in tools:
                if not re.fullmatch(r"[\w.+-]+", tool):
                    out.append(t("{where}: needs takes the name of a program, not {tool!r}", where=where, tool=tool))
        used: set[str] = set()
        for shell, command in r.variants.items():
            base, at, system = shell.partition("@")
            if base not in SHELLS:
                out.append(t("{where}: unknown shell {shell}", where=where, shell=shell))
            if at and system not in SYSTEMS:
                out.append(t("{where}: unknown system in {shell}: use {systems}", where=where, shell=shell,
                             systems=', '.join(SYSTEMS)))
            if not at and not command.strip():
                out.append(t("{where}: empty {shell} variant", where=where, shell=shell))
            if any(ord(c) < 32 and c not in "\n\t" or ord(c) == 127 for c in command):
                out.append(t("{where}: the {shell} variant holds a control character", where=where, shell=shell))
            if looks_secret(command):
                out.append(t("{where}: the {shell} variant looks like it holds a secret", where=where, shell=shell))
            used.update(PARAM.findall(command))
            if base == "any" and r.steps.get(shell):
                out.append(t("{where}: a script needs a shell: any cannot say how to stop at a step that fails",
                             where=where))
        for name in sorted(used - set(r.params)):
            out.append(t("{where}: parameter {name} is used but not declared", where=where, name=name))
        for name in sorted(set(r.params) - used):
            out.append(t("{where}: parameter {name} is declared but not used", where=where, name=name))
        for name, spec in r.params.items():
            out.extend(f"{where}: {line}" for line in _param_problems(name, spec))
        for shell in r.verified:
            base, at, system = shell.partition("@")
            if base not in FALLBACK or (at and system not in SYSTEMS):
                out.append(t("{where}: verified names an unknown shell {shell}", where=where, shell=shell))
    return out


def _dump(data: object) -> str:
    return yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=100)


def dump(recipes: list[Recipe]) -> str:
    """The text of a recipe file."""
    written = FORMAT if any(r.is_script for r in recipes) else PLAIN_FORMAT
    return _dump({"format": written, "recipes": [r.to_dict() for r in recipes]})


def _write(path: Path, text: str) -> None:
    """Write a file whole or not at all: a power cut must not leave half a store."""
    path = path.resolve()  # a file linked from elsewhere stays a link
    draft = path.with_name(path.name + ".draft")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text(text, encoding="utf-8", newline="\n")
        os.replace(draft, path)
    except OSError as exc:
        raise StoreError(f"{path}: {exc}") from exc


def write_yaml(path: Path, data: object) -> None:
    _write(path, _dump(data))


def _is_personal(path: Path) -> bool:
    """False for a file of the seeds or of a team."""
    path = path.resolve()
    return not any(path.is_relative_to(folder.resolve()) for name, folder in stores() if name != "personal")


def save_file(path: Path, recipes: list[Recipe]) -> None:
    """Write a recipe file whole. Comments in the file are not kept.

    A file of the seeds or of a team is never written: the recipes that changed go to the personal store, where they
    win over the original.
    """
    if _is_personal(path):
        _write(path, dump(recipes))
        return
    before = {r.id: r.to_dict() for r in load_file(path)}
    for r in recipes:
        if before.get(r.id) != r.to_dict():
            put(r)


def _folder_of(recipe: Recipe) -> Path:
    """The folder a changed recipe is written in: the project's for one of its own, else the personal store."""
    current = project.folder() if recipe.of_project else None
    return current or store_dir()


def store_file(name: str, folder: Path | None = None) -> Path:
    """The path of a file of the personal store (or of `folder`), from the name a person gives."""
    folder = folder or store_dir()
    path = folder / (name if name.endswith(".yaml") else name + ".yaml")
    if not path.resolve().is_relative_to(folder.resolve()):
        raise StoreError(t("{name}: not a file of the store", name=name))
    return path


def _holding(recipe_id: str, folder: Path) -> tuple[Path, list[Recipe]] | None:
    """The file of this folder that holds this recipe, with its content."""
    for path in files(folder) if folder.is_dir() else []:
        content = load_file(path)
        if any(r.id == recipe_id for r in content):
            return path, content
    return None


def put(recipe: Recipe, file: str = "local", old_id: str | None = None) -> Path:
    """Write one recipe in its project or in the personal store: in place when it (or `old_id`) is there, else at the end of `file`."""
    old_id = old_id or recipe.id
    folder = _folder_of(recipe)
    held = _holding(old_id, folder)
    if held:
        path, content = held
        content = [recipe if r.id == old_id else r for r in content]
    else:
        path = store_file(file, folder)
        content = (load_file(path) if path.is_file() else []) + [recipe]
    _write(path, dump(content))
    return path


def take_out(recipe: Recipe) -> Path | None:
    """Remove a recipe from its project or from the personal store; None when it is not there."""
    held = _holding(recipe.id, _folder_of(recipe))
    if held is None:
        return None
    path, content = held
    _write(path, dump([r for r in content if r.id != recipe.id]))
    return path


def move(recipe: Recipe, file: str, old_id: str) -> Path:
    """Put a recipe, known until now as `old_id`, in this file of the store it is in."""
    folder = _folder_of(recipe)
    target, held = store_file(file, folder), _holding(old_id, folder)
    if held is None or held[0].resolve() == target.resolve():
        return put(recipe, file, old_id)
    path, content = held
    # written in its new place first: a stop between the two leaves it twice, never lost
    _write(target, dump((load_file(target) if target.is_file() else []) + [recipe]))
    _write(path, dump([r for r in content if r.id != old_id]))
    return target
