import io

import pytest
from helpers import asked, fake_model

from shell_hub import explain
from shell_hub.cli import main


def with_answer(tmp_path, answer):
    return ["--with", fake_model(tmp_path, {"Explain a command": answer})]


def test_explain_a_command(hub_home, tmp_path, capsys):
    answer = "Extracts an archive.\ntar  the program\n-x  extract\n-z  gunzip\n-f  the file\na.tgz  the archive\n"
    assert main(["explain", "tar -xzf a.tgz", "--shell", "bash", *with_answer(tmp_path, answer)]) == 0
    out = capsys.readouterr()
    assert out.out == answer and "says nothing" not in out.err
    assert "tar -xzf a.tgz" in asked(tmp_path)[-1]


def test_explain_a_recipe_with_its_purpose(hub_home, tmp_path, capsys):
    assert main(["explain", "tail-follow", "--shell", "pwsh", *with_answer(tmp_path, "-Wait and -Tail")]) == 0
    assert capsys.readouterr().out.startswith("[pwsh] Get-Content {{file}} -Wait -Tail {{lines}}\n")
    assert "Suivre un journal en direct" in asked(tmp_path)[-1]


def test_explain_a_recipe_the_shell_in_use_cannot_run(hub_home, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HUB_SHELL", "cmd")
    assert main(["explain", "tail-follow", *with_answer(tmp_path, "-n -f")]) == 0
    assert capsys.readouterr().out.startswith("[bash] tail")
    assert main(["explain", "tail-follow", "--shell", "cmd", *with_answer(tmp_path, "x")]) == 2


def test_explain_reads_stdin(hub_home, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("ls | wc -l\n"))
    assert main(["explain", "-", *with_answer(tmp_path, "-l  lines")]) == 0
    assert "ls | wc -l" in asked(tmp_path)[-1]


def test_explain_says_what_is_left_out_and_what_is_dangerous(hub_home, tmp_path, capsys):
    assert main(["explain", "rm -rf --one-file-system x", "--shell", "bash", *with_answer(tmp_path, "-r  recursive")]) == 0
    err = capsys.readouterr().err
    assert "says nothing of -rf, --one-file-system" in err and "careful: this command deletes" in err


def test_explain_never_sends_a_secret(hub_home, tmp_path, capsys):
    assert main(["explain", "curl --token abcdef123456", *with_answer(tmp_path, "x")]) == 2
    assert asked(tmp_path) == []


@pytest.mark.parametrize("command, shell, explanation, left", [
    ("tar -xzf a", "bash", "-xzf  extract", []),
    ("tar -xzf a", "bash", "-x -z", ["-xzf"]),
    ("ls -la", "bash", "-l and -a", []),
    ("dir /a /s", "cmd", "/a  all", ["/s"]),
    ("ls /etc", "bash", "", []),
    ("ls -Name x", "pwsh", "-name", []),
    ("echo '-x -y'", "bash", "", []),
    ("curl --fail-early x", "bash", "--fail", ["--fail-early"]),
])
def test_not_explained(command, shell, explanation, left):
    assert explain.not_explained(command, shell, explanation) == left


def test_tidy_removes_escapes():
    assert explain.tidy("\x1b[31mred\x1b[0m\x07 \r\nb\u202e  \n") == "red\nb"


def test_language(monkeypatch):
    monkeypatch.setenv("HUB_LANG", "fr")
    assert explain.build_prompt("ls", "bash").endswith("Language of the answer: fr.")
    monkeypatch.setenv("HUB_LANG", "C.UTF-8")
    assert explain.language() == "English"


def test_explain_finds_a_recipe_by_its_alias(hub_home, tmp_path, capsys):
    from shell_hub.store import Recipe, put
    put(Recipe(id="mine", intent="essai", variants={"bash": "ls -a"}, aliases=["other"]))
    assert main(["explain", "other", "--shell", "bash", *with_answer(tmp_path, "-a  all")]) == 0
    assert capsys.readouterr().out.startswith("[bash] ls -a")
