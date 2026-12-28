"""What a release needs beside its packages: its notes, and the manifests scoop and winget read.

    python tools/packages.py version
    python tools/packages.py notes
    python tools/packages.py scoop ZIP [--at ADDRESS]
    python tools/packages.py winget ZIP --to FOLDER [--at ADDRESS]

`notes` prints the entry of CHANGELOG.md for the version in src/shell_hub/__init__.py. `scoop` prints the manifest of
the zip that holds the Windows program; ADDRESS is where the zip will be, the release of this version by default. `winget`
writes the three files that microsoft/winget-pkgs wants for a version; sending them there is done by hand.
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


def _released(package: Path, root: Path) -> str:
    return f"{REPO}/releases/download/v{version(root)}/{package.name}"


def scoop(package: Path, address: str | None = None, root: Path = ROOT) -> dict:
    return {
        "version": version(root),
        "description": "One memory of favourite commands for every shell",
        "homepage": REPO,
        "license": "MIT",
        "url": address or _released(package, root),
        "hash": hashlib.sha256(package.read_bytes()).hexdigest(),
        "extract_dir": "hub",
        "bin": "hub.exe",
    }


def winget(package: Path, address: str | None = None, root: Path = ROOT) -> dict[str, str]:
    """File name -> text."""
    name = "RoJLD.ShellHub"
    shared = {"PackageIdentifier": name, "PackageVersion": version(root)}
    installer = {
        "InstallerType": "zip",
        "NestedInstallerType": "portable",
        "NestedInstallerFiles": [{"RelativeFilePath": "hub\\hub.exe", "PortableCommandAlias": "hub"}],
        "ArchiveBinariesDependOnPath": True,  # hub.exe needs the files beside it: no link to it alone
        "Installers": [{"Architecture": "x64", "InstallerUrl": address or _released(package, root),
                        "InstallerSha256": hashlib.sha256(package.read_bytes()).hexdigest().upper()}],
    }
    words = {
        "PackageLocale": "en-US", "Publisher": "RoJLD", "PublisherUrl": REPO.rpartition("/")[0],
        "PackageName": "shell-hub", "PackageUrl": REPO, "License": "MIT", "LicenseUrl": f"{REPO}/blob/main/LICENSE",
        "ShortDescription": "One memory of favourite commands for every shell", "Moniker": "shell-hub",
        "Tags": ["bash", "cli", "cmd", "powershell", "shell", "snippets"],
    }
    out = {}
    for kind, suffix, content in (("version", "", {"DefaultLocale": "en-US"}), ("installer", ".installer", installer),
                                  ("defaultLocale", ".locale.en-US", words)):
        held = {**shared, **content, "ManifestType": kind, "ManifestVersion": "1.10.0"}
        # JSON values are YAML too, and need no library
        lines = "".join(f"{key}: {json.dumps(value)}\n" for key, value in held.items())
        schema = f"https://aka.ms/winget-manifest.{kind}.1.10.0.schema.json"
        out[f"{name}{suffix}.yaml"] = f"# yaml-language-server: $schema={schema}\n\n{lines}"
    return out


def main() -> None:
    parser = argparse.ArgumentParser(prog="packages")
    sub = parser.add_subparsers(dest="what", required=True)
    sub.add_parser("version")
    sub.add_parser("notes")
    p = sub.add_parser("scoop")
    p.add_argument("zip", type=Path)
    p.add_argument("--at")
    p = sub.add_parser("winget")
    p.add_argument("zip", type=Path)
    p.add_argument("--to", type=Path, required=True)
    p.add_argument("--at")
    args = parser.parse_args()
    if args.what == "winget":
        args.to.mkdir(parents=True, exist_ok=True)
        for name, text in winget(args.zip, args.at).items():
            (args.to / name).write_text(text, encoding="utf-8")
        return
    if args.what == "version":
        text = version() + "\n"
    elif args.what == "notes":
        text = notes()
    else:
        text = json.dumps(scoop(args.zip, args.at), indent=4) + "\n"
    sys.stdout.buffer.write(text.encode("utf-8"))


if __name__ == "__main__":
    main()
