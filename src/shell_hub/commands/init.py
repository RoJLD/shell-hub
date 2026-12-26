"""hub init: write the seed recipes into the store."""

from __future__ import annotations

import argparse
from importlib import resources
from pathlib import Path

from ..store import (
    StoreError,
    hub_home,
    store_dir,
)


def _free_backup(path: Path) -> Path:
    """The first free name beside a file: git.yaml.bak, then git.yaml.bak2, and so on."""
    number = 1
    while True:
        backup = path.with_name(f"{path.name}.bak{number if number > 1 else ''}")
        if not backup.exists():
            return backup
        number += 1


def cmd_init(args: argparse.Namespace) -> int:
    target = store_dir()
    target.mkdir(parents=True, exist_ok=True)
    copied = kept = saved = 0
    for seed in sorted(resources.files("shell_hub").joinpath("seeds").iterdir(), key=lambda p: p.name):
        if not seed.name.endswith(".yaml"):
            continue
        dest = target / seed.name
        if dest.exists() and not args.refresh:
            kept += 1
            continue
        text = seed.read_text(encoding="utf-8")
        try:
            # Compared as bytes: a file saved in another encoding is kept like any other, not decoded.
            if dest.exists() and dest.read_bytes().replace(b"\r\n", b"\n") != text.encode("utf-8"):
                backup = _free_backup(dest)
                dest.replace(backup)
                saved += 1
                print(f"{dest.name}: the file that was there is kept as {backup.name}")
            dest.write_text(text, encoding="utf-8", newline="\n")
        except OSError as exc:
            raise StoreError(f"{dest}: {exc}") from exc
        copied += 1
    print(f"{target}: {copied} seed files written, {kept} already there and left as they are")
    if saved:
        print("if you had changed one, its .bak holds your version: copy your recipes to local.yaml, each under "
              "an id of its own")
    print(f"keep it in git:   git -C \"{hub_home()}\" init")
    print("PowerShell:       add to $PROFILE:   Invoke-Expression (& hub shell-init pwsh | Out-String)")
    print("bash (Git Bash, WSL): add to ~/.bashrc:  eval \"$(hub shell-init bash)\"")
    return 0


def register(sub) -> None:
    p = sub.add_parser("init", help="write the seed recipes into the store (never overwrites)")
    p.add_argument("--refresh", action="store_true",
                   help="write the seed files again from this version; your other files are left alone, "
                        "a seed file that differs is kept beside it as .bak")
    p.set_defaults(run=cmd_init)
