"""hub go: the folder comes from yazi or zoxide, and only a `cd` is printed. Both programs are played by scripts."""

import io
import os
import sys

import pytest

from shell_hub.cli import main
from shell_hub.commands import go


@pytest.fixture
def tools(hub_home, tmp_path, monkeypatch):
    """`tools(yazi=..., zoxide=...)` installs them: where yazi is left (None: Q), the folders zoxide lists."""
    calls = []

    def install(yazi=False, zoxide=False):
        present = {"yazi": yazi is not False, "zoxide": zoxide is not False}
        monkeypatch.setattr(go.shutil, "which", lambda name: name if present.get(name) else None)

        def run(argv, **options):
            calls.append(argv)
            if argv[0] == "yazi":
                if yazi is not None:
                    with open(argv[2].partition("=")[2], "wb") as handle:
                        handle.write(os.fsencode(yazi))
                return go.subprocess.CompletedProcess(argv, 0)
            return go.subprocess.CompletedProcess(argv, 0 if zoxide else 1, "".join(f"{f}\n" for f in zoxide), "")

        monkeypatch.setattr(go.subprocess, "run", run)
        return calls

    monkeypatch.delenv("HUB_QUERY", raising=False)
    monkeypatch.chdir(tmp_path)
    return install


def test_the_folder_yazi_was_left_in_becomes_a_cd(tools, tmp_path, capsys):
    folder = tmp_path / "it's here"
    calls = tools(yazi=str(folder))
    assert main(["go", "--shell", "bash"]) == 0
    assert calls[0][:2] == ["yazi", os.getcwd()]
    assert capsys.readouterr().out == f"cd {go._word(str(folder), 'bash')}\n"


@pytest.mark.parametrize("left", [None, "here"])
def test_leaving_with_q_uppercase_or_in_the_same_folder_writes_nothing(tools, capsys, left):
    tools(yazi=os.getcwd() if left else None)
    assert main(["go", "--shell", "bash"]) == 1
    assert capsys.readouterr() == ("", "")


def test_words_start_yazi_in_the_best_folder_of_zoxide(tools, tmp_path, monkeypatch, capsys):
    best, other = str(tmp_path / "best"), str(tmp_path / "other")
    calls = tools(yazi=best, zoxide=[best, other])
    monkeypatch.setenv("HUB_QUERY", " my  project ")
    assert main(["go", "--shell", "pwsh"]) == 0
    assert calls[0] == ["zoxide", "query", "--list", "--", "my", "project"]
    assert calls[1][:2] == ["yazi", best]
    assert capsys.readouterr().out == f"cd '{best}'\n"


def test_a_folder_that_exists_is_taken_as_it_is(tools, tmp_path):
    (tmp_path / "src").mkdir()
    calls = tools(yazi=None, zoxide=["/elsewhere"])
    assert main(["go", "src"]) == 1
    assert calls == [["yazi", os.path.abspath("src"), calls[0][2]]]


@pytest.mark.parametrize("zoxide, said", [([], "zoxide knows no folder"), (False, "it is not installed")])
def test_a_line_that_names_no_folder_is_kept(tools, monkeypatch, capsys, zoxide, said):
    calls = tools(yazi="/elsewhere", zoxide=zoxide)
    monkeypatch.setenv("HUB_QUERY", "git commit -m 'half typed'")
    assert main(["go"]) == 2
    out, err = capsys.readouterr()
    assert out == "" and err.startswith("\nhub: ") and said in err
    assert not any(call[0] == "yazi" for call in calls)


@pytest.mark.parametrize("answer, code", [("2", 0), ("", 1), ("9", 1)])
def test_without_yazi_the_folders_of_zoxide_are_a_numbered_list(tools, tmp_path, monkeypatch, capsys, answer, code):
    folders = [str(tmp_path / "a"), str(tmp_path / "b")]
    tools(zoxide=folders)
    monkeypatch.setattr(sys, "stdin", io.StringIO(answer + "\n"))
    assert main(["go", "--shell", "bash"]) == code
    out, err = capsys.readouterr()
    assert out == (f"cd {go._word(folders[1], 'bash')}\n" if code == 0 else "")
    assert f"  2  {folders[1]}" in err


def test_without_yazi_and_zoxide_the_hub_says_what_is_missing(tools, capsys):
    tools()
    assert main(["go"]) == 2
    assert "needs yazi" in capsys.readouterr().err


@pytest.mark.parametrize("zoxide, said", [(True, "  1  "), (False, "use Git Bash in Windows Terminal")])
def test_yazi_is_not_opened_in_the_window_of_git_bash(tools, tmp_path, monkeypatch, capsys, zoxide, said):
    calls = tools(yazi="/elsewhere", zoxide=[str(tmp_path / "a")] if zoxide else False)
    monkeypatch.setattr(go, "in_git_bash_window", lambda: True)
    monkeypatch.setattr(sys, "stdin", io.StringIO("1\n"))
    assert main(["go", "--shell", "bash"]) == (0 if zoxide else 2)
    assert said in capsys.readouterr().err
    assert not any(call[0] == "yazi" for call in calls)


def test_a_yazi_that_fails_is_told(tools, monkeypatch, capsys):
    tools(yazi=None)
    monkeypatch.setattr(go.subprocess, "run", lambda argv, **_: go.subprocess.CompletedProcess(argv, 3))
    assert main(["go"]) == 2
    assert "code 3" in capsys.readouterr().err


@pytest.mark.parametrize("shell, folder, line", [
    ("bash", "/a b/$x", "cd '/a b/$x'"),
    ("pwsh", r"C:\it's", r"cd 'C:\it''s'"),
    ("pwsh", r"C:\photos [2026]", r"Set-Location -LiteralPath 'C:\photos [2026]'"),
    ("cmd", r"D:\a b", r'cd /d "D:\a b"'),
])
def test_the_cd_of_each_shell(shell, folder, line):
    assert go.cd_line(folder, shell) == line


@pytest.mark.parametrize("shell, key", [("pwsh", "'Ctrl+o'"), ("bash", r'"\C-o"'), ("zsh", "'^O'")])
def test_the_key_binding_of_each_shell(capsys, shell, key):
    assert main(["go", "--init", shell]) == 0
    assert key in capsys.readouterr().out
