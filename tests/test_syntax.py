import os
import shutil
from importlib import resources
from pathlib import Path

import pytest

from shell_hub import syntax
from shell_hub.store import load

GOOD = {
    "bash": "for f in *.log; do echo \"$f {{n}}\"; done",
    "zsh": "for f in *.log; do echo \"$f {{n}}\"; done",
    "fish": "for f in *.log; echo $f {{n}}; end",
    "pwsh": "Get-ChildItem | ForEach-Object { $_.{{n}} }",
    "nu": "ls | where size > {{n}}",
}
BAD = {
    "bash": "for f in *.log; do echo {{n}}",
    "zsh": "for f in *.log; do echo {{n}}",
    "fish": "for f in *.log; echo {{n}}",
    "pwsh": "Get-ChildItem | ForEach-Object { {{n}}",
    "nu": "ls | where (size > {{n}}",
}


@pytest.mark.parametrize("shell", sorted(GOOD))
def test_the_shell_reads_the_command(shell):
    if not syntax.readers(shell):
        pytest.skip(f"{shell} is not installed here")
    fine, errors = syntax.check(GOOD[shell], shell)
    assert fine and not errors
    fine, errors = syntax.check(BAD[shell], shell)
    assert errors and not fine
    assert "cannot read it: " in errors[0] and len(errors[0]) > 25


@pytest.mark.parametrize("shell, command", [
    ("bash", "touch {path}"), ("bash", "$(touch {path})"), ("zsh", "touch {path}"), ("fish", "touch {path}"),
    ("pwsh", "New-Item '{path}'"), ("pwsh", "$(New-Item '{path}')"), ("nu", "touch '{path}'"),
])
def test_nothing_is_run(tmp_path, shell, command):
    syntax.check(command.format(path=(tmp_path / "made").as_posix()), shell)
    assert not (tmp_path / "made").exists()


def test_a_shell_without_a_reader_checks_nothing(monkeypatch):
    assert syntax.check("dir (", "cmd") == ([], [])
    monkeypatch.setattr(shutil, "which", lambda name: None)
    assert syntax.check("ls (", "fish") == ([], [])


def test_a_command_that_loads_a_module_is_not_read():
    assert syntax.check("using module ./x.psm1", "pwsh") == ([], [])


@pytest.mark.skipif(os.name != "nt", reason="Windows only")
def test_the_bash_that_starts_wsl_is_left_alone(monkeypatch, tmp_path):
    monkeypatch.setenv("ProgramFiles", str(tmp_path))
    monkeypatch.setattr(shutil, "which", lambda name: r"C:\Windows\System32\bash.exe")
    assert syntax.readers("bash") == []


def test_every_seed_is_read_by_its_shell():
    for recipe in load(Path(str(resources.files("shell_hub").joinpath("seeds")))):
        for shell, command in recipe.variants.items():
            if command.strip() and not shell.startswith("pwsh"):  # one PowerShell start per seed is slow; CI runs those seeds for real
                assert syntax.check(command, shell.partition("@")[0])[1] == [], recipe.id
