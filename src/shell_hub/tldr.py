"""Recipes made from the pages of tldr-pages (https://github.com/tldr-pages/tldr).

The pages are under CC BY 4.0, not under this project's MIT licence: none of them is kept in this repo or in the
package. A person asks for a page, it is downloaded for them, and each recipe made from it names its page, its authors
and its licence in `notes`, which follows the recipe when it is edited or exported.

They live in `~/.hub/team/tldr`, one file per page, and not in the personal store: `hub sync` does not send them, a
seed or a recipe of the person never loses its id to one, and they do not count as recipes the person added.

A page says for which system its commands are, never for which shell. `spellings` keeps a command for a shell only
when that shell reads it as it is written.
"""

from __future__ import annotations

import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import danger
from .messages import t
from .store import PARAM, PLAIN_FORMAT, Recipe, StoreError, files, hub_home, load_file, problems, write_yaml

RAW = "https://raw.githubusercontent.com/tldr-pages/tldr/main"
SEEN_AT = "https://github.com/tldr-pages/tldr/blob/main"
LICENSE = "https://creativecommons.org/licenses/by/4.0/"
PLATFORMS = ("common", "linux", "osx", "windows")
PREFIX = "tldr-"  # how the id of an imported recipe starts

PAGE = re.compile(r"[a-z0-9][a-z0-9._+-]*")
_HOLE = re.compile(r"\{\{(.+?)\}\}(?!\})")
_OPTION = re.compile(r"\[([^\[\]]*\|[^\[\]]*)\]")  # {{[-m|--message]}}: two ways to write one option
_KEYS = re.compile(r"^[<:]|<(Ctrl|Alt|Shift|Esc|Enter|Space|Tab|\w)\b[^<>]*>")  # keys to press, not a command
_PATH = re.compile(r"^(\w:)?[\\/]|(path|chemin)[\\/]|^https?://")
_CMDLET = re.compile(r"[A-Z][A-Za-z]*-[A-Za-z]+")
_PROGRAM = re.compile(r"[\w.+-]+")
_VALUE = "HUBVALUE"  # stands for a parameter while a command is read

# What bash, PowerShell, cmd and Nushell all read the same way: bare words, and double quotes with nothing to replace.
_DOUBLE = re.compile(r'"[^"$`\\%!]*"')
_SINGLE = re.compile(r"'[^'\"]*'")
_WORDS = re.compile(r"(?:(?!-\w+[.:])[\w./:+=-][\w./:+=@-]*(?:\s+|$))+", re.ASCII)
_WINDOWS_WORDS = re.compile(r"(?:(?!-\w+[.:])[\w./:+=\\*?-][\w./:+=@\\*?-]*(?:\s+|$))+", re.ASCII)

# Names that are something else in PowerShell, cmd or Nushell than the program a common page speaks of.
_OTHERWISE = frozenset(
    "[ alias bg cat cd chdir clear compare convert cp date diff do dir du echo erase eval exec exit expand export fc fg "
    "find first for format function group hash help history if jobs join kill last less let link ls man md mkdir more "
    "mount move mv open pause popd print printf ps pushd pwd r read rm rmdir sc select seq set shift sleep sort source "
    "split start table tee test time timeout touch trap type ulimit umask unalias uname unset wait wget where which "
    "whoami while write begin catch class data dynamicparam else elseif end enum filter finally foreach from in inlinescript "
    "param parallel process sequence switch throw try until using workflow".split())
_POSIX_BUILTINS = frozenset(
    "[ alias bg bind break builtin caller case cd command compgen complete continue coproc declare dirs disown do echo "
    "enable eval exec exit export false fc fg for function getopts hash help history if jobs kill let local logout "
    "mapfile popd printf pushd pwd read readonly return select set shift shopt source suspend test time times trap true "
    "type typeset ulimit umask unalias unset until wait while".split())
_CMD_BUILTINS = frozenset(
    "assoc break call cd chdir cls color copy date del dir echo endlocal erase exit for ftype goto if md mkdir mklink "
    "move path pause popd prompt pushd rd rem ren rename rmdir set setlocal shift start time title type ver verify "
    "vol".split())


def folder() -> Path:
    return hub_home() / "team" / "tldr"


def imported(recipe: Recipe) -> bool:
    """True for a recipe made from a page, also once the person changed it or received it in a file."""
    return recipe.id.startswith(PREFIX)


def page_name(text: str) -> str:
    """The file name of a page, from what a person types: `git commit` is git-commit."""
    name = "-".join(text.lower().split())
    if not PAGE.fullmatch(name):
        raise StoreError(t("{name}: not the name of a tldr page", name=text))
    return name


def fetch(url: str) -> str | None:
    """The text at this address, None when there is nothing there."""
    import urllib.error  # here only: half the start-up time of every other command
    import urllib.request

    request = urllib.request.Request(url, headers={"User-Agent": "shell-hub"})
    try:
        with urllib.request.urlopen(request, timeout=15) as answer:
            return answer.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise StoreError(t("cannot read the tldr pages: {url} answered {code}", url=url, code=exc.code)) from exc
    except (OSError, UnicodeDecodeError) as exc:
        raise StoreError(t("cannot read the tldr pages: {exc}", exc=exc)) from exc


def _find(page: str, platform: str, language: str) -> tuple[str, str] | None:
    """(path in the tldr repo, text) of a page for one system, in English when nobody translated it."""
    for root in dict.fromkeys(("pages" if language == "en" else f"pages.{language}", "pages")):
        path = f"{root}/{platform}/{page}.md"
        text = fetch(f"{RAW}/{path}")
        if text is not None:
            return path, text
    return None


def _plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).lower()


def _param_name(hole: str) -> str:
    """A name for a value, from the example the page gives: `path/to/file.txt` is file."""
    if hole.startswith(("http://", "https://")):
        return "url"
    if not re.search(r"[^\W\d]", hole):
        return "number" if hole.isdecimal() else "value"
    first = re.split(r"[\\/]", hole.split()[0].rstrip("\\/"))[-1]
    stem = first.split(".")[0] or first
    name = re.sub(r"[^a-z0-9]+", "_", _plain(stem)).strip("_")
    if " " in hole:  # file1 file2 ...
        name = name.rstrip("0123456789_") or name
    return name[:30] if re.match(r"[a-z]", name) else "value"


def _command(written: str, risky: bool) -> tuple[str, dict[str, dict]] | None:
    """The command with the hub's parameters in place of the page's, or None when the hub cannot hold it."""
    params: dict[str, dict] = {}
    names: dict[str, str] = {}
    out, end = "", 0
    for match in _HOLE.finditer(written):
        hole = match.group(1).strip()
        out += written[end:match.start()]
        end = match.end()
        option = _OPTION.fullmatch(hole)
        if option:
            out += option.group(1).split("|")[-1]  # the long one says what it does
            continue
        if not hole or "{" in hole or "}" in hole:
            return None
        if hole not in names:
            base = name = _param_name(hole)
            number = 1
            while name in params:
                number += 1
                name = f"{base}_{number}"
            names[hole] = name
            params[name] = {"help": hole}
            if hole.isdecimal() and not risky:
                params[name]["default"] = hole
        name = names[hole]
        # A quoted value followed by text would be two words in PowerShell.
        if _PATH.search(hole) and " " not in hole and written[end:end + 1] in ("", " ", '"', "'"):
            params[name]["quote"] = True
        out += "{{" + name + "}}"
    out += written[end:]
    return out.replace("\\{", "{").replace("\\}", "}"), params


def _programs(bare: str) -> list[str]:
    """The first word of each part of a command, the one after sudo included."""
    out = []
    for part in re.split(r"[|;]+|&&", bare):
        words = part.split()
        if words[:1] == ["sudo"] and len(words) > 1 and not words[1].startswith("-"):
            out.append("sudo")
            words = words[1:]
        out += words[:1]
    return out


def spellings(command: str, platform: str, about: str = "", own_windows: bool = False,
              ) -> tuple[dict[str, str], dict[str, list[str]]]:
    """(spelling key -> command, spelling key -> programs it needs) for a command of a page.

    `about` is what the page says of the command; `own_windows` tells that Windows has a page of its own by this name,
    so that the common one speaks of another program.
    """
    bare = PARAM.sub(_VALUE, command)
    starts_with_value = command.startswith("{{")
    simple = _DOUBLE.sub("q", bare)
    first = "" if starts_with_value else (bare.split() or [""])[0]
    if platform == "windows":
        if _CMDLET.fullmatch(first) or ("PowerShell" in about and "Command Prompt" not in about):
            return {"pwsh": command}, {}
        if first.lower() in _CMD_BUILTINS:
            return {"cmd": command}, {}
        keys = ["cmd"]
        if first and _WINDOWS_WORDS.fullmatch(simple):
            keys.append("pwsh")
        return dict.fromkeys(keys, command), {"": [first]} if _PROGRAM.fullmatch(first) else {}

    programs = _programs(_SINGLE.sub("q", simple))
    needs = [] if starts_with_value else [
        p for p in dict.fromkeys(programs) if _PROGRAM.fullmatch(p) and _VALUE not in p and p not in _POSIX_BUILTINS]
    wanted = {"": needs} if needs else {}
    if platform != "common":
        return {f"bash@{'macos' if platform == 'osx' else platform}": command}, wanted
    # PowerShell reads `2048 x` as a number, and `"a"@"b"` as the start of a text of several lines
    same = (first[:1].isalpha() and '"@' not in command
            and not any(p in _OTHERWISE or p == "sudo" or "=" in p for p in programs)
            and (not own_windows or first == "curl"))
    if same and _WORDS.fullmatch(simple):
        if first == "curl":  # Windows PowerShell 5.1 has another command by this name
            return {"any": command, "pwsh": "curl.exe" + command[4:]}, wanted
        return {"any": command}, wanted
    parts = [p.strip() for p in _SINGLE.sub("q", simple).split("|")]
    if same and "curl" not in programs and all(_WORDS.fullmatch(p) for p in parts):
        return {"bash": command, "pwsh": command}, wanted
    return {"bash": command}, wanted


def _intent(line: str) -> str:
    line = re.sub(r"\[(\w+)\](?=\w)|(?<=\w)\[(\w+)\]", lambda m: m.group(1) or m.group(2), line)  # [c]reate
    return line.strip().rstrip(":").strip().replace("`", "")


def _id(page: str, command: str) -> str:
    """An id that says what the command does, and stays when the page puts its examples in another order."""
    words = re.sub(r"[^a-z0-9]+", "-", _plain(PARAM.sub(" ", command.removeprefix("sudo ")))).strip("-")
    base = re.sub(r"[^a-z0-9]+", "-", page).strip("-")
    rest = words.removeprefix(base).strip("-")
    return (PREFIX + base + (f"-{rest}" if rest else ""))[:60].strip("-")


def recipes_of(page: str, platform: str, path: str, text: str, own_windows: bool = False,
               ) -> tuple[list[Recipe], int, list[str]]:
    """(recipes, number of examples left out, other pages this one sends to)."""
    about = "\n".join(line[1:].strip() for line in text.splitlines() if line.startswith(">"))
    notes = t("Adapted from tldr-pages, by its contributors, CC BY 4.0 ({license}): {page}", license=LICENSE,
              page=f"{SEEN_AT}/{path}")
    out: list[Recipe] = []
    left, elsewhere = 0, []
    intent = ""
    for line in text.splitlines():
        if line.startswith("- "):
            intent = _intent(line[2:])
            continue
        if not (line.startswith("`") and line.rstrip().endswith("`") and intent):
            continue
        written = line.strip()[1:-1].strip()
        if written.startswith("tldr ") and page != "tldr":  # the page of an alias, or of a name with several meanings
            other = re.match(r"[\w.+-]+(?: [\w.+-]+)*", re.sub(r"\{\{.*?\}\}|--?p\w*", "", written[5:]).strip())
            if other and other.group() != page:
                elsewhere.append(other.group())
            continue
        risky = bool(danger.guess(written, "bash"))
        made = None if _KEYS.search(written) or not written.isprintable() else _command(written, risky)
        if made is None:
            left += 1
            continue
        command, params = made
        variants, needs = spellings(command, platform, about, own_windows)
        recipe = Recipe(id=_id(page, command), intent=intent, variants=variants, tags=[page, "tldr"], params=params,
                        needs=needs, notes=notes, danger=any(danger.guess(v, s) for s, v in variants.items()))
        if problems([recipe]):
            left += 1
            continue
        out.append(recipe)
    return out, left, elsewhere


def get(page: str, language: str) -> tuple[list[Recipe], int, list[str]] | None:
    """What `recipes_of` finds in this page for every system, ids made unique; None when there is no such page."""
    with ThreadPoolExecutor(len(PLATFORMS)) as pool:
        texts = dict(zip(PLATFORMS, pool.map(lambda p: _find(page, p, language), PLATFORMS), strict=True))
    if not any(texts.values()):
        return None
    recipes: list[Recipe] = []
    left, elsewhere = 0, []
    for platform, found in texts.items():
        if found is None:
            continue
        made, lost, others = recipes_of(page, platform, *found, own_windows=texts["windows"] is not None)
        recipes += made
        left += lost
        elsewhere += others
    taken: set[str] = set()
    for recipe in recipes:
        base, number = recipe.id, 1
        while recipe.id in taken:
            number += 1
            recipe.id = f"{base}-{number}"
        taken.add(recipe.id)
    return recipes, left, list(dict.fromkeys(elsewhere))


def pages() -> dict[str, list[Recipe]]:
    """The pages imported so far, with their recipes."""
    return {path.stem: load_file(path) for path in files(folder())} if folder().is_dir() else {}


def save(page: str, recipes: list[Recipe]) -> None:
    write_yaml(folder() / f"{page}.yaml", {"format": PLAIN_FORMAT, "recipes": [r.to_dict() for r in recipes]})


def remove(page: str) -> bool:
    path = folder() / f"{page}.yaml"
    if not path.is_file():
        return False
    path.unlink()
    return True
