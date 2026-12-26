"""Run the seed recipes for real, in each shell this machine has.

Not a pytest file: CI runs it once per system (`python tests/smoke_seeds.py`). Each shell gets a fresh sandbox (a few
files and a small git repo), every case renders a seed with safe values and runs it; a non-zero exit is a failure.
Recipes that kill, need a network, a daemon or a terminal are run by `tests/smoke_live.py`.

    python tests/smoke_seeds.py [--json FILE]
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from importlib import resources
from pathlib import Path
from typing import Any

from shell_hub.store import load

# recipe id -> parameter values; a dict keyed by shell overrides them for that shell.
CASES: dict[str, dict] = {
    "list-hidden": {},
    "find-text": {"text": "mot"},
    "find-file": {},
    "count-lines": {"file": "a.log"},
    "disk-usage": {},
    "biggest-files": {"count": "3"},
    "json-field": {"file": "f.json", "field": "name"},
    "extract-archive": {"archive": "ar.tar", "dest": "out", "pwsh": {"archive": "ar.zip", "dest": "out"}},
    "file-hash": {"file": "a.log"},
    "ps-list": {},
    "which": {"program": "git"},
    "env-set": {"name": "HUB_SMOKE", "value": "1"},
    "env-get": {"name": "PATH"},
    "env-list": {},
    "path-show": {},
    "alias-create": {},
    "git-branches-recent": {},
    "git-log-graph": {"count": "5"},
    "git-search-history": {"text": "mot"},
    "git-stash-all": {},
    "git-clean-merged": {},
    "git-undo-last-commit": {},
}

# The same recipes on a folder and files whose names hold spaces; run first, before a case moves the files.
SPACED: dict[str, dict] = {
    "list-hidden": {"path": "un dossier"},
    "find-text": {"text": "mot", "path": "un dossier"},
    "find-file": {"path": "un dossier"},
    "count-lines": {"file": "a b.log"},
    "disk-usage": {"path": "un dossier"},
    "biggest-files": {"path": "un dossier", "count": "3"},
    "json-field": {"file": "f g.json", "field": "name"},
    "extract-archive": {"archive": "a r.tar", "dest": "un dossier",
                        "pwsh": {"archive": "a r.zip", "dest": "un dossier"}},
    "file-hash": {"file": "a b.log"},
}

# What a spaced case must print: a shell that splits the name can still end with exit code 0.
EXPECTED = {
    ("find-text", "*"): r"c\.log",
    ("biggest-files", "*"): "300000",
    ("disk-usage", "pwsh"): "0[.,][1-9]",
}

# (recipe id, runner) pairs that cannot pass, with the reason.
SKIP = {
    (recipe, f"{runner}@darwin"): why
    for recipe, why in {"biggest-files": "needs GNU find, as the recipe's note says"}.items()
    for runner in ("bash", "zsh", "fish")
}
NEEDS = {("json-field", shell): "jq" for shell in ("bash", "zsh", "fish")}


def runners() -> dict[str, tuple[str, list[str], str]]:
    """runner name -> (recipe shell, argv prefix, script suffix) for what this machine has."""
    found: dict[str, tuple[str, list[str], str]] = {}
    if os.name == "nt":
        git_bash = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Git" / "bin" / "bash.exe"
        if git_bash.is_file():
            found["gitbash"] = ("bash", [str(git_bash)], ".sh")
        for name in ("pwsh", "powershell"):
            if path := shutil.which(name):
                found[name] = ("pwsh", [path, "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                                        "Bypass", "-File"], ".ps1")
        found["cmd"] = ("cmd", ["cmd", "/d", "/c"], ".cmd")
    else:
        for name in ("bash", "zsh", "fish"):
            if path := shutil.which(name):
                found[name] = (name, [path], f".{name}")
        if path := shutil.which("pwsh"):
            found["pwsh"] = ("pwsh", [path, "-NoProfile", "-NonInteractive", "-File"], ".ps1")
    return found


def git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def sandbox(root: Path) -> None:
    (root / "a.log").write_text("hello\nmot ici\nfin\n", encoding="utf-8", newline="\n")
    (root / "f.json").write_text('{"name": "x"}\n', encoding="utf-8")
    with tarfile.open(root / "ar.tar", "w") as tar:
        tar.add(root / "a.log", arcname="a.log")
    with zipfile.ZipFile(root / "ar.zip", "w") as archive:
        archive.write(root / "a.log", "a.log")
    (root / "out").mkdir()
    (root / "un dossier").mkdir()
    shutil.copy(root / "a.log", root / "un dossier" / "c.log")
    (root / "un dossier" / "big.bin").write_bytes(b"0" * 300000)
    for name, spaced in (("a.log", "a b.log"), ("f.json", "f g.json"), ("ar.tar", "a r.tar"), ("ar.zip", "a r.zip")):
        shutil.copy(root / name, root / spaced)
    git(root, "init", "-q", "-b", "main")
    git(root, "add", "a.log")
    git(root, "commit", "-q", "-m", "one")
    git(root, "add", "f.json")
    git(root, "commit", "-q", "-m", "two")


def script_text(shell: str, command: str) -> str:
    if shell == "pwsh":
        return ("$ErrorActionPreference = 'Stop'\n$global:LASTEXITCODE = 0\n" + command
                + "\nif ($LASTEXITCODE) { exit $LASTEXITCODE }\n")
    if shell == "cmd":
        return "@echo off\r\n" + command + "\r\n"
    return command + "\n"


def env_for(runner: str, env: dict[str, str]) -> dict[str, str]:
    """The environment this runner needs to behave as when a person starts it."""
    if runner == "powershell":
        # Started under PowerShell 7, Windows PowerShell 5.1 would inherit a module path
        # that makes it load 7's modules; without it, it builds its own.
        return {k: v for k, v in env.items() if k.upper() != "PSMODULEPATH"}
    if runner == "cmd":
        # Started from Git Bash, cmd would find GNU find before its own.
        system = str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32")
        out = {k: v for k, v in env.items() if k.upper() != "PATH"}
        out["PATH"] = system + os.pathsep + os.environ["PATH"]
        return out
    return env


def main() -> int:
    seeds = Path(str(resources.files("shell_hub").joinpath("seeds")))
    recipes = {r.id: r for r in load(seeds)}
    env = dict(os.environ, GIT_AUTHOR_NAME="smoke", GIT_AUTHOR_EMAIL="smoke@example.com",
               GIT_COMMITTER_NAME="smoke", GIT_COMMITTER_EMAIL="smoke@example.com", GIT_PAGER="cat", PAGER="cat")
    os.environ.update({k: env[k] for k in env if k.startswith("GIT_")})
    results = []
    for runner, (shell, argv, suffix) in runners().items():
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "box"
            root.mkdir()
            sandbox(root)
            cases = [(i, v, True) for i, v in SPACED.items()] + [(i, v, False) for i, v in CASES.items()]
            for recipe_id, values, spaced in cases:
                recipe = recipes[recipe_id]
                found = recipe.variant_for(shell)
                row: dict[str, Any] = {"runner": runner, "shell": shell, "id": recipe_id, "key": found[0] if found else None}
                reason = SKIP.get((recipe_id, f"{runner}@{sys.platform}"))
                tool = NEEDS.get((recipe_id, shell))
                if found is None:
                    row.update(state="none")
                elif reason:
                    row.update(state="skip", why=reason)
                elif tool and not shutil.which(tool):
                    row.update(state="skip", why=f"{tool} is not installed here")
                else:
                    params = {k: v for k, v in values.items() if not isinstance(v, dict)}
                    params.update(values.get(shell, {}))
                    command = recipe.render(shell, params)
                    script = Path(tmp) / f"case{suffix}"
                    script.write_text(script_text(shell, command), encoding="utf-8", newline="")
                    try:
                        done = subprocess.run([*argv, str(script)], cwd=root, env=env_for(runner, env), capture_output=True,
                                              text=True, encoding="utf-8", errors="replace", timeout=120,
                                              stdin=subprocess.DEVNULL)
                        output = (done.stdout + done.stderr).strip()
                        wanted = EXPECTED.get((recipe_id, "*")) or EXPECTED.get((recipe_id, shell))
                        good = done.returncode == 0 and (not spaced or not wanted or re.search(wanted, output))
                        row.update(state="ok" if good else "FAIL", rc=done.returncode,
                                   command=command, output=output[-400:])
                    except subprocess.TimeoutExpired:
                        row.update(state="FAIL", rc=None, command=command, output="timeout after 120 s")
                results.append(row)
    for row in results:
        if row["state"] == "none":
            continue
        print(f"{row['state']:<4} {row['runner']:<10} {row['id']:<22} {row.get('why', row.get('command', ''))}")
        if row["state"] == "FAIL":
            output = row.get("output", "").replace("\n", "\n     ")
            print(f"     rc={row.get('rc')}  {output}")
    failed = [r for r in results if r["state"] == "FAIL"]
    ran = [r for r in results if r["state"] in ("ok", "FAIL")]
    print(f"\n{len(ran) - len(failed)} of {len(ran)} ran clean on {sys.platform}")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(results, indent=1), encoding="utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
