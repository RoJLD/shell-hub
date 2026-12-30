"""hub init: make the personal store, and take out the copies of the seeds that hub 0.3 and older wrote there."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from .. import profiles, scripts
from ..messages import t
from ..store import (
    Recipe,
    StoreError,
    load,
    load_file,
    read_marks,
    save_file,
    seeds_dir,
    store_dir,
    write_marks,
)
from ._common import detect_shell

# Fingerprints of every seed recipe that hub 0.1 to 0.3 copied into the store. Seeds are read from the package
# since then, so this list never grows.
_SHIPPED = frozenset((
    "03f784056fdd 04e5cb163a23 0636e8cf26c4 0b4e381c8eb9 0f3b66e8197c 15a1743a0965 17f4d972a6e0 1c691622ee67 "
    "208b89217157 224d75fed388 26dc7db01862 30b1e84b7eba 33243c182d4f 37173063a4d6 3ff777971975 48f7517bdc75 "
    "4d467b096237 57e6e648ea52 5c0b517192de 5eb13903b803 6659e54647dd 6b8acebb20cb 7c19336fcd7d 80571c7439de "
    "8f2e0ec4edc7 902d688e9164 904e4511eee3 925e027f873c 9789d20211a4 983f5794fdb1 99c6b5152adf 9b3af2619d9e "
    "ae33e28952d0 b434159dde01 bdedfcc2d92b c4a30455510e c8750ecc020d c8d82e600ebc c8fd82647d22 cea2dedc6204 "
    "e3d6f6d3dfd6 e5108f3e77f0 e5c5fc863005 ee25ac479a5a ef495ba4def6 f038f9e2fbe0 f6c2cc3992a5 fb68be300569 "
    "ff2d7b18e3c7 "
).split())


def _fingerprint(recipe: Recipe) -> str:
    content = {k: v for k, v in recipe.to_dict().items() if k != "verified"}
    return hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]


def seed_copies(recipes: list[Recipe]) -> list[Recipe]:
    """The recipes that are a seed copied as it was, not the person's own version of it."""
    return [r for r in recipes if _fingerprint(r) in _SHIPPED]


def _free_backup(path: Path) -> Path:
    """The first free name beside a file: git.yaml.bak, then git.yaml.bak2, and so on."""
    number = 1
    while True:
        backup = path.with_name(f"{path.name}.bak{number if number > 1 else ''}")
        if not backup.exists():
            return backup
        number += 1


def _take_out_copies(path: Path, seeds: dict[str, Recipe]) -> int:
    """Leave in this file only what the person wrote; what they had verified stays verified."""
    content = load_file(path)
    copies = seed_copies(content)
    if not copies:
        return 0
    verified, hidden = read_marks()
    for r in copies:
        seed = seeds.get(r.id)
        for shell in r.verified if seed else []:
            spelling = r.variant_for(shell, "")
            if spelling and shell not in seed.verified and seed.variant_for(shell, "") == spelling:
                verified.setdefault(r.id, {})[shell] = spelling[1]
    backup = _free_backup(path)
    try:
        backup.write_bytes(path.read_bytes())
        write_marks(verified, hidden)
        rest = [r for r in content if r not in copies]
        if rest:
            save_file(path, rest)
        else:
            path.unlink()
    except OSError as exc:
        raise StoreError(f"{path}: {exc}") from exc
    print(t("{name}: {count} copies of seed recipes taken out, {kept} recipes of yours kept; the file as it was is "
            "{backup}", name=path.name, count=len(copies), kept=len(rest), backup=backup.name))
    return len(copies)


def cmd_init(args: argparse.Namespace) -> int:
    target = store_dir()
    try:
        target.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise StoreError(f"{target}: {exc}") from exc
    try:
        scripts.save()
    except OSError as exc:
        raise StoreError(f"{scripts.folder()}: {exc}") from exc
    seeds = {r.id: r for r in load(seeds_dir())}
    for path in sorted(target.rglob("*.yaml")):
        try:
            _take_out_copies(path, seeds)
        except StoreError as exc:
            print(t("left as it is: {exc}", exc=exc))
    print(t("{folder}: your recipes; the {count} seed recipes are read from the installed hub", folder=target,
            count=len(seeds)))
    print(t("keep it in a private git repo:   hub sync init --remote <address>"))
    print(t("\nCtrl+G opens the picker once this line is in the profile of your shell, from the next terminal on:"))
    used = detect_shell()
    for shell in sorted(profiles.LINES, key=lambda s: s != used):  # the one in use first, then those found here
        if shell != used and not profiles.here(shell):
            continue
        if shell in profiles.FIRST:
            print("  " + t("{shell}, once: {line}", shell=shell, line=profiles.FIRST[shell]))
        there = " " + t("(already there)") if profiles.loaded_from(shell) else ""
        if profiles.slow(shell):
            there = " " + t("(in place of the line with `hub shell-init`, which starts the hub in each new terminal)")
        print(f"  {shell:<5} {profiles.NAMES[shell]:<26} {profiles.line(shell)}{there}")
    return 0


def register(sub) -> None:
    p = sub.add_parser("init", help="make your store, and take out the seed copies an older hub left in it")
    p.add_argument("--refresh", action="store_true", help=argparse.SUPPRESS)  # seeds now follow the package
    p.set_defaults(run=cmd_init)
