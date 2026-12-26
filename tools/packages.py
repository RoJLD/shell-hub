"""What a release needs beside its packages: its notes, and the manifest scoop reads.

    python tools/packages.py version
    python tools/packages.py notes
    python tools/packages.py scoop ZIP [--at ADDRESS]

`notes` prints the entry of CHANGELOG.md for the version in src/shell_hub/__init__.py. `scoop` prints the manifest of
the zip that holds the Windows program; ADDRESS is where the zip will be, the release of this version by default.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = "https://github.com/RoJLD/shell-hub"


def version(root: Path = ROOT) -> str:
    found = re.search(r'__version__ = "([^"]+)"', (root / "src/shell_hub/__init__.py").read_text(encoding="utf-8"))
    if not found:
        raise SystemExit("packages: no version in src/shell_hub/__init__.py")
    return found.group(1)


def notes(root: Path = ROOT) -> str:
    log = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    found = re.search(rf"^## {re.escape(version(root))}(?![\w.])[^\n]*\n(.*?)(?=^## |\Z)", log, re.MULTILINE | re.DOTALL)
    if not found or not found.group(1).strip():
        raise SystemExit(f"packages: CHANGELOG.md says nothing about {version(root)}")
    return found.group(1).strip() + "\n"


def scoop(package: Path, address: str | None = None, root: Path = ROOT) -> dict:
    return {
        "version": version(root),
        "description": "One memory of favourite commands for every shell",
        "homepage": REPO,
        "license": "Unknown",
        "url": address or f"{REPO}/releases/download/v{version(root)}/{package.name}",
        "hash": hashlib.sha256(package.read_bytes()).hexdigest(),
        "extract_dir": "hub",
        "bin": "hub.exe",
    }


def main() -> None:
    parser = argparse.ArgumentParser(prog="packages")
    sub = parser.add_subparsers(dest="what", required=True)
    sub.add_parser("version")
    sub.add_parser("notes")
    p = sub.add_parser("scoop")
    p.add_argument("zip", type=Path)
    p.add_argument("--at")
    args = parser.parse_args()
    if args.what == "version":
        text = version() + "\n"
    elif args.what == "notes":
        text = notes()
    else:
        text = json.dumps(scoop(args.zip, args.at), indent=4) + "\n"
    sys.stdout.buffer.write(text.encode("utf-8"))


if __name__ == "__main__":
    main()
