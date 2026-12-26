"""Upgrade an installed hub for real with `hub update`, from a package that carries a higher version.

Not a pytest file: CI runs it once per system. On Windows this is what shows that hub.exe can be replaced while it
runs. Everything happens in a temporary folder.

    python tests/smoke_update.py
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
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
        env = dict(os.environ, HUB_HOME=str(box / "home"))
        subprocess.run([hub, "init"], check=True, env=env)
        subprocess.run([hub, "update", "--from", str(higher)], check=True, env=env)
        after = subprocess.run([hub, "--version"], check=True, env=env, capture_output=True, text=True).stdout.strip()
        subprocess.run([hub, "check"], check=True, env=env)
    print(f"after the update: {after}")
    return 0 if after == f"hub {HIGHER}" else 1


if __name__ == "__main__":
    sys.exit(main())
