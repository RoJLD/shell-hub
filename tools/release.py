"""Gather the change notes of `changes/` into CHANGELOG.md under a new version.

    python tools/release.py 0.4.0

Sets the version in src/shell_hub/__init__.py, writes the notes under a new heading at the top of the
changelog and removes them from changes/. Run it on the branch that is about to be merged, once.
"""

from __future__ import annotations

import datetime
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def release(version: str, root: Path = ROOT, today: str | None = None) -> list[str]:
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise SystemExit(f"release: {version} is not a version like 0.4.0")
    notes = sorted(p for p in (root / "changes").glob("*.md") if p.name != "README.md")
    lines: list[str] = []
    for note in notes:
        lines += [line.rstrip() for line in note.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not lines:
        raise SystemExit("release: no change note in changes/, nothing to release")
    init = root / "src" / "shell_hub" / "__init__.py"
    text = init.read_text(encoding="utf-8")
    current = re.search(r'__version__ = "([^"]+)"', text).group(1)
    if tuple(map(int, version.split("."))) <= tuple(map(int, current.split("."))):
        raise SystemExit(f"release: {version} is not above the current {current}")
    init.write_text(text.replace(f'"{current}"', f'"{version}"'), encoding="utf-8")
    changelog = root / "CHANGELOG.md"
    log = changelog.read_text(encoding="utf-8")
    at = log.index("\n## ")
    day = today or datetime.date.today().isoformat()
    entry = f"\n## {version} ({day})\n\n" + "\n".join(lines) + "\n"
    changelog.write_text(log[:at] + entry + log[at:], encoding="utf-8")
    for note in notes:
        note.unlink()
    return lines


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    done = release(sys.argv[1])
    print(f"{sys.argv[1]}: {len(done)} lines moved into CHANGELOG.md")
