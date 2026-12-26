"""Upgrade an installed hub for real with `hub update`, from a package that carries a higher version.

Not a pytest file: CI runs it once per system. On Windows the update goes on after hub has ended, since hub.exe cannot
be replaced while it runs: this waits for it. Everything happens in a temporary folder.

    python tests/smoke_update.py
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HIGHER = "99.0.0"


def wheel(source: Path, out: Path) -> Path:
    subprocess.run([sys.executable, "-m", "pip", "wheel", "-q", "--no-deps", "-w", str(out), str(source)], check=True)
    return next(out.glob("*.whl"))


def main() -> int:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        box = Path(tmp)
        source = box / "source"
        source.mkdir()
        for name in ("pyproject.toml", "README.md"):
            shutil.copy(ROOT / name, source)
        shutil.copytree(ROOT / "src", source / "src", ignore=shutil.ignore_patterns("*.egg-info", "__pycache__"))
        current = wheel(source, box / "current")
        init = source / "src" / "shell_hub" / "__init__.py"
        text = init.read_text(encoding="utf-8")
        init.write_text(re.sub(r'__version__ = ".*"', f'__version__ = "{HIGHER}"', text), encoding="utf-8")
        shutil.rmtree(source / "build", ignore_errors=True)
        higher = wheel(source, box / "higher")

        venv.create(box / "env", with_pip=True)
        scripts = box / "env" / ("Scripts" if os.name == "nt" else "bin")
        subprocess.run([str(scripts / "python"), "-m", "pip", "install", "-q", str(current)], check=True)
        hub = str(scripts / "hub")
        env = dict(os.environ, HUB_HOME=str(box / "home"), HUB_NO_TTY="1")
        subprocess.run([hub, "init"], check=True, env=env)
        subprocess.run([hub, "update", "--from", str(higher)], check=True, env=env)
        # Read the folder rather than start hub, which would hold hub.exe during its replacement.
        end = time.monotonic() + 90
        # One known file, not a walk: pip moves folders away meanwhile.
        python = f"python{sys.version_info.major}.{sys.version_info.minor}"
        library = box / "env" / ("Lib" if os.name == "nt" else f"lib/{python}") / "site-packages"
        while not (library / f"shell_hub-{HIGHER}.dist-info" / "RECORD").is_file() and time.monotonic() < end:
            time.sleep(1)
        time.sleep(3 if os.name == "nt" else 0)
        after = subprocess.run([hub, "--version"], check=True, env=env, capture_output=True, text=True).stdout.strip()
        subprocess.run([hub, "check"], check=True, env=env)
    print(f"after the update: {after}")
    return 0 if after == f"hub {HIGHER}" else 1


if __name__ == "__main__":
    sys.exit(main())
