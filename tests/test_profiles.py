"""Where the Ctrl+G line goes, and what init and doctor say about it."""

import shlex
from importlib import resources
from pathlib import Path

import pytest

from shell_hub import profiles
from shell_hub.cli import main
from shell_hub.commands.shell_init import SCRIPTS


@pytest.fixture
def home(tmp_path, monkeypatch):
    folder = tmp_path / "home"
    folder.mkdir()
    monkeypatch.setattr(Path, "home", lambda: folder)
    monkeypatch.setattr(profiles, "_documents", lambda: folder / "Documents")
    monkeypatch.setenv("LOCALAPPDATA", str(folder / "Local"))
    monkeypatch.setenv("APPDATA", str(folder / "Roaming"))
    monkeypatch.delenv("ZDOTDIR", raising=False)
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    return folder


@pytest.mark.parametrize("shell", sorted(profiles.LINES))
def test_the_line_is_found_in_a_profile_but_not_in_a_comment(shell, home):
    profile = profiles.files(shell)[0]
    profile.parent.mkdir(parents=True, exist_ok=True)
    assert profiles.loaded_from(shell) == []
    if shell == "cmd":  # Clink loads the script itself
        line = resources.files("shell_hub").joinpath("shell", "hub.lua").read_text(encoding="utf-8")
    else:
        line = profiles.LINES[shell]
        profile.write_text(f"# {line}\n", encoding="utf-8")
        assert profiles.loaded_from(shell) == []
    profile.write_text(f"alias x=y\n{line}\n", encoding="utf-8")
    assert profiles.loaded_from(shell) == [profile]


def test_a_profile_written_in_utf_16(home):
    profile = profiles.files("pwsh")[-1]
    profile.parent.mkdir(parents=True, exist_ok=True)
    profile.write_text(profiles.LINES["pwsh"] + "\n", encoding="utf-16")
    assert profiles.loaded_from("pwsh") == [profile]


def test_every_shell_with_a_script_has_its_line():
    assert set(profiles.LINES) == {"cmd" if name == "clink" else name for name in SCRIPTS}


def test_init_starts_with_the_shell_in_use(hub_home, home, monkeypatch, capsys):
    capsys.readouterr()
    monkeypatch.setattr(profiles, "here", lambda shell: shell != "nu")
    monkeypatch.setenv("HUB_SHELL", "zsh")
    (home / ".zshrc").write_text(profiles.line("zsh"), encoding="utf-8")
    assert main(["init"]) == 0
    said = capsys.readouterr().out.splitlines()
    lines = [line for line in said if any(f" {name} " in line for name in profiles.NAMES.values())]
    assert len(lines) == len(profiles.LINES) - 1  # not the one that is not installed
    assert "~/.zshrc" in lines[0] and lines[0].endswith("(already there)")
    assert not any("already there" in line for line in lines[1:])


def test_doctor_says_whether_ctrl_g_is_loaded(hub_home, home, capsys):
    assert main(["doctor", "--shell", "bash"]) == 0
    assert "not found in ~/.bashrc: add . " in capsys.readouterr().out
    (home / ".bashrc").write_text(profiles.line("bash"), encoding="utf-8")
    assert main(["doctor", "--shell", "bash"]) == 0
    said = capsys.readouterr().out
    assert f"loaded by {home / '.bashrc'}" in said and "faster" not in said
    assert main(["doctor", "--shell", "cmd"]) == 0
    assert "needs Clink, then once: hub shell-init clink" in capsys.readouterr().out


OLD_LINES = {
    "pwsh": "Invoke-Expression (& hub shell-init pwsh | Out-String)",
    "bash": 'eval "$(hub shell-init bash)"',
    "zsh": 'eval "$(hub shell-init zsh)"',
    "fish": "hub shell-init fish | source",
}


@pytest.mark.parametrize("shell", sorted(OLD_LINES))
def test_the_line_that_starts_the_hub_still_counts_and_the_faster_one_is_offered(shell, hub_home, home, monkeypatch, capsys):
    profile = profiles.files(shell)[0]
    profile.parent.mkdir(parents=True, exist_ok=True)
    profile.write_text(OLD_LINES[shell] + "\n", encoding="utf-8")
    assert profiles.loaded_from(shell) == profiles.slow(shell) == [profile]
    assert main(["doctor", "--shell", shell]) == 0
    said = capsys.readouterr().out
    assert "faster: run `hub init`" in said and profiles.line(shell) in said
    monkeypatch.setenv("HUB_SHELL", shell)
    assert main(["init"]) == 0
    assert f"{profiles.line(shell)} (in place of the line" in capsys.readouterr().out
    profile.write_text(profiles.line(shell) + "\n", encoding="utf-8")
    assert profiles.loaded_from(shell) == [profile] and profiles.slow(shell) == []


def test_the_line_follows_the_home_of_the_hub(tmp_path, monkeypatch):
    monkeypatch.delenv("HUB_HOME", raising=False)
    assert profiles.line("pwsh") == '. "$HOME/.hub/shell/hub.ps1"'
    folder = tmp_path / "l'autre dossier"
    monkeypatch.setenv("HUB_HOME", str(folder))
    path = folder.as_posix() + "/shell/hub."
    assert profiles.line("pwsh") == ". '" + path.replace("'", "''") + "ps1'"
    assert shlex.split(profiles.line("bash")) == [".", path + "bash"]
    assert profiles.line("nu") == profiles.LINES["nu"]
