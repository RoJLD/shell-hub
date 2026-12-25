"""Run the seed recipes for real, in each shell this machine has.

Not a pytest file: CI runs it once per system (`python tests/smoke_seeds.py`). Each shell gets a fresh sandbox (a few
files and a small git repo), every case renders a seed with safe values and runs it; a non-zero exit is a failure.
Recipes that kill, need a network, a daemon or a terminal are not run here.

    python tests/smoke_seeds.py [--json FILE]
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from importlib import resources
from pathlib import Path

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

# (recipe id, runner) pairs that cannot pass, with the reason.
SKIP = {
    ("biggest-files", "bash@darwin"): "needs GNU find, as the recipe's note says",
}
NEEDS = {("json-field", "bash"): "jq"}


def runners() -> dict[str, tuple[str, list[str], str]]:
    """runner name -> (recipe shell, argv prefix, script suffix) for what this machine has."""
    found: dict[str, tuple[str, list[str], str]] = {}
    if os.name == "nt":
        git_bash = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Git" / "bin" / "bash.exe"
        if git_bash.is_file():
            found["gitbash"] = ("bash", [str(git_bash)], ".sh")
        for name in ("pwsh", "powershell"):
            if shutil.which(name):
                found[name] = ("pwsh", [shutil.which(name), "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                                        "Bypass", "-File"], ".ps1")
        found["cmd"] = ("cmd", ["cmd", "/d", "/c"], ".cmd")
    else:
        if shutil.which("bash"):
            found["bash"] = ("bash", [shutil.which("bash")], ".sh")
        if shutil.which("pwsh"):
            found["pwsh"] = ("pwsh", [shutil.which("pwsh"), "-NoProfile", "-NonInteractive", "-File"], ".ps1")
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
            for recipe_id, values in CASES.items():
                recipe = recipes[recipe_id]
                found = recipe.variant_for(shell)
                row = {"runner": runner, "shell": shell, "id": recipe_id, "key": found[0] if found else None}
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
                        run_env = env
                        if runner == "powershell":
                            # Started under PowerShell 7, Windows PowerShell 5.1 would inherit a module path
                            # that makes it load 7's modules; without it, it builds its own.
                            run_env = {k: v for k, v in env.items() if k.upper() != "PSMODULEPATH"}
                        done = subprocess.run([*argv, str(script)], cwd=root, env=run_env, capture_output=True,
                                              text=True, encoding="utf-8", errors="replace", timeout=120,
                                              stdin=subprocess.DEVNULL)
                        output = (done.stdout + done.stderr).strip()
                        row.update(state="ok" if done.returncode == 0 else "FAIL", rc=done.returncode,
                                   command=command, output=output[-400:])
                    except subprocess.TimeoutExpired:
                        row.update(state="FAIL", rc=None, command=command, output="timeout after 120 s")
                results.append(row)
    for row in results:
        if row["state"] == "none":
            continue
        print(f"{row['state']:<4} {row['runner']:<10} {row['id']:<22} {row.get('why', row.get('command', ''))}")
        if row["state"] == "FAIL":
            print("     rc=%s  %s" % (row.get("rc"), row.get("output", "").replace("\n", "\n     ")))
    failed = [r for r in results if r["state"] == "FAIL"]
    ran = [r for r in results if r["state"] in ("ok", "FAIL")]
    print(f"\n{len(ran) - len(failed)} of {len(ran)} ran clean on {sys.platform}")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(results, indent=1), encoding="utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
