"""Where the Ctrl+G line goes, and what init and doctor say about it."""

from pathlib import Path

import pytest

from shell_hub import profiles
from shell_hub.cli import main


@pytest.fixture
def home(tmp_path, monkeypatch):
    folder = tmp_path / "home"
    folder.mkdir()
    monkeypatch.setattr(Path, "home", lambda: folder)
    monkeypatch.setattr(profiles, "_documents", lambda: folder / "Documents")
    monkeypatch.delenv("ZDOTDIR", raising=False)
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    return folder


@pytest.mark.parametrize("shell", sorted(profiles.LINES))
def test_the_line_is_found_in_a_profile_but_not_in_a_comment(shell, home):
    profile = profiles.files(shell)[0]
    profile.parent.mkdir(parents=True, exist_ok=True)
    assert profiles.loaded_from(shell) == []
    profile.write_text(f"# {profiles.LINES[shell]}\n", encoding="utf-8")
    assert profiles.loaded_from(shell) == []
    profile.write_text(f"alias x=y\n{profiles.LINES[shell]}\n", encoding="utf-8")
    assert profiles.loaded_from(shell) == [profile]


def test_a_profile_written_in_utf_16(home):
    profile = profiles.files("pwsh")[-1]
    profile.parent.mkdir(parents=True, exist_ok=True)
    profile.write_text(profiles.LINES["pwsh"] + "\n", encoding="utf-16")
    assert profiles.loaded_from("pwsh") == [profile]


def test_a_shell_without_a_binding_has_no_profile(home):
    assert profiles.files("cmd") == [] and profiles.loaded_from("cmd") == []


def test_init_starts_with_the_shell_in_use(hub_home, home, monkeypatch, capsys):
    capsys.readouterr()
    monkeypatch.setenv("HUB_SHELL", "zsh")
    (home / ".zshrc").write_text(profiles.LINES["zsh"], encoding="utf-8")
    assert main(["init"]) == 0
    lines = [line for line in capsys.readouterr().out.splitlines() if "shell-init" in line]
    assert len(lines) == len(profiles.LINES)
    assert "~/.zshrc" in lines[0] and lines[0].endswith("(already there)")
    assert not any("already there" in line for line in lines[1:])


def test_doctor_says_whether_ctrl_g_is_loaded(hub_home, home, capsys):
    assert main(["doctor", "--shell", "bash"]) == 0
    assert "not found in ~/.bashrc: add eval" in capsys.readouterr().out
    (home / ".bashrc").write_text(profiles.LINES["bash"], encoding="utf-8")
    assert main(["doctor", "--shell", "bash"]) == 0
    assert f"loaded by {home / '.bashrc'}" in capsys.readouterr().out
    assert main(["doctor", "--shell", "cmd"]) == 0
    assert "Ctrl+G" not in capsys.readouterr().out
