"""Run the seed recipes in the shells `smoke_seeds.py` does not know, and the newer seeds in every shell.

Each case runs in a fresh sandbox. A shell that is not on this machine is skipped.
"""

import os
import re
import shutil
import subprocess
import sys

import pytest
import smoke_seeds

from shell_hub.store import load, seeds_dir

SEEDS = {r.id: r for r in load(seeds_dir())}

# recipe id -> values, and what the output must hold ("" when the exit code says enough)
NEW = {
    "copy-folder": ({"path": "un dossier", "dest": "la copie"}, ""),
    "recent-files": ({"path": "un dossier"}, r"c\.log"),
    "create-archive": ({"path": "un dossier", "archive": "neuve a.tar.gz"}, ""),
    "list-archive": ({"archive": "a r.tar"}, r"a\.log"),
    "compare-files": ({"file": "a.log", "other": "a b.log"}, ""),
    "replace-text": ({"file": "a b.log", "old": "mot", "new": "nom"}, ""),
    "first-lines": ({"file": "a b.log", "lines": "2"}, r"mot ici(?!.*fin)"),
    "sort-unique": ({"file": "a b.log"}, r"(?s)fin.*hello.*mot"),
    "free-space": ({}, ""),
    "delete-folder": ({"path": "un dossier"}, ""),
    "local-ip": ({}, r"127\.0\.0\.1|\d+\.\d+\.\d+\.\d+"),
    "git-diff-staged": ({}, ""),
    "git-file-history": ({"file": "a.log"}, "mot ici"),
    "git-switch-branch": ({"branch": "main"}, ""),
    "git-discard-file": ({"file": "a.log"}, ""),
    "memory-top": ({"count": "3"}, ""),
    "venv-create": ({"path": "un env"}, ""),
}
# What must be on the disk afterwards: (recipe id) -> (path, present)
LEFT = {
    "copy-folder": ("la copie/c.log", True),
    "create-archive": ("neuve a.tar.gz", True),
    "delete-folder": ("un dossier", False),
    "venv-create": ("un env/pyvenv.cfg", True),
}


def runners():
    found = smoke_seeds.runners()
    if os.name != "nt":
        for name in ("zsh", "fish", "nu"):
            if shutil.which(name):
                quiet = {"zsh": ["-f"], "fish": ["--no-config"], "nu": ["--no-config-file"]}[name]
                found[name] = (name, [shutil.which(name), *quiet], f".{name}")
    return found


RUNNERS = runners()


def cases():
    for runner, (shell, _, _) in RUNNERS.items():
        for recipe_id, (values, expected) in NEW.items():
            yield runner, recipe_id, values, expected
        if shell in ("zsh", "fish", "nu"):
            for spaced, listed in ((True, smoke_seeds.SPACED), (False, smoke_seeds.CASES)):
                for recipe_id, values in listed.items():
                    wanted = smoke_seeds.EXPECTED.get((recipe_id, "*"), "") if spaced else ""
                    if (recipe_id, shell) == ("biggest-files", "nu"):
                        wanted = r"big\.bin"  # Nushell prints 300.0 kB
                    yield runner, recipe_id, {k: v for k, v in values.items() if isinstance(v, str)}, wanted


@pytest.mark.parametrize("runner, recipe_id, values, expected", list(cases()))
def test_a_seed_runs(tmp_path, monkeypatch, runner, recipe_id, values, expected):
    shell, argv, suffix = RUNNERS[runner]
    recipe = SEEDS[recipe_id]
    if recipe.variant_for(shell) is None:
        pytest.skip(f"no spelling for {shell}")
    if recipe.missing_tools(shell):
        pytest.skip(f"not installed here: {recipe.missing_tools(shell)}")
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "smoke")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "smoke@example.com")
    monkeypatch.setenv("GIT_PAGER", "cat")
    if os.name != "nt":
        monkeypatch.setenv("TERM", "xterm")  # with TERM=linux and no terminal, pwsh prints tables 0 columns wide
    if runner == "powershell":
        monkeypatch.delenv("PSMODULEPATH", raising=False)
    box = tmp_path / "box"
    box.mkdir()
    smoke_seeds.sandbox(box)
    if shell == "pwsh" and recipe_id == "create-archive":
        values = {**values, "archive": "neuve a.zip"}
    script = tmp_path / f"case{suffix}"
    command = recipe.render(shell, values)
    # Windows PowerShell 5.1 reads a script without a mark in the local code page
    script.write_text(smoke_seeds.script_text(shell, command), encoding="utf-8-sig" if shell == "pwsh" else "utf-8",
                      newline="")
    done = subprocess.run([*argv, str(script)], cwd=box, capture_output=True, stdin=subprocess.DEVNULL, timeout=120)
    output = (done.stdout + done.stderr).decode("utf-8", "replace")
    assert done.returncode == 0, f"{command}\n{output}"
    assert re.search(expected, output), f"{command}\n{output}"
    if recipe_id in LEFT:
        name, present = LEFT[recipe_id]
        if values.get("archive", "").endswith(".zip"):
            name = values["archive"]
        assert (box / name).exists() is present, command
    if recipe_id == "replace-text":
        assert (box / "a b.log").read_bytes() == b"hello\nnom ici\nfin\n"


def test_sixty_seeds_with_related_recipes_that_exist():
    assert len(SEEDS) >= 60
    for recipe in SEEDS.values():
        assert set(recipe.see_also) <= set(SEEDS), recipe.id


@pytest.mark.skipif(sys.platform == "win32", reason="the names of the systems, not the machine, are under test")
def test_a_spelling_can_belong_to_one_system(monkeypatch):
    recipe = SEEDS["port-listen"]
    seen = set()
    for system in ("linux", "macos", "windows"):
        monkeypatch.setenv("HUB_SYSTEM", system)
        seen.add(recipe.render("bash").split()[0])
    assert seen == {"ss", "lsof", "netstat"}
