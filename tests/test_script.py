import io
import shutil
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path

import pytest
from helpers import by_id

from shell_hub import steps
from shell_hub.cli import main
from shell_hub.commands.script import chosen
from shell_hub.store import FORMAT, StoreError, load, parse, problems

SCRIPT = """\
format: 3
recipes:
- id: deploy
  intent: Mettre en ligne
  params: {branch: {default: main}}
  variants:
    pwsh:
    - git pull origin {{branch}}
    - npm run build
    bash:
    - git pull origin {{branch}}
    - npm run build
"""


POWERSHELLS = ("pwsh", "powershell")  # PowerShell 7, and the 5.1 of Windows


def ran(shell, command):
    program = shutil.which(shell)
    if not program:
        pytest.skip(f"{shell} is not here")
    flags = ["-NoProfile", "-NonInteractive", "-Command"] if shell in POWERSHELLS else ["-c"]
    done = subprocess.run([program, *flags, command], capture_output=True, text=True, timeout=60)
    return done.stdout.split()


def joined(parts, shell):
    return steps.join(parts, "pwsh" if shell in POWERSHELLS else shell)


@pytest.mark.parametrize("fail", ["a program", "a cmdlet"])
@pytest.mark.parametrize("shell", ["bash", "zsh", "fish", *POWERSHELLS])
def test_a_script_stops_at_the_first_step_that_fails(shell, fail):
    fail = "Get-Item ./zz-not-here" if fail == "a cmdlet" else f'"{Path(sys.executable).as_posix()}" -c "exit(3)"'
    if shell in POWERSHELLS:
        fail = f"& {fail}" if fail.startswith('"') else fail
    several = "echo two; echo three"
    assert ran(shell, joined(["echo one", several, "echo four"], shell)) == ["one", "two", "three", "four"]
    assert ran(shell, joined(["echo one", fail, several, "echo four"], shell)) == ["one"]
    assert ran(shell, joined(["echo one", f"echo two; {fail}", "echo four"], shell)) == ["one", "two"]
    assert ran(shell, joined(["echo one # a note", "echo two"], shell)) == ["one", "two"]


@pytest.mark.parametrize("shell", ["bash", "zsh"])
def test_steps_of_several_lines_and_alternatives_stay_whole(shell):
    assert ran(shell, steps.join(["cat <<END\na\nEND", "echo b"], shell)) == ["a", "b"]
    assert ran(shell, steps.join(["false", "true || echo no", "echo b || echo c"], shell)) == []


@pytest.mark.parametrize("shell", POWERSHELLS)
def test_a_here_string_of_powershell_keeps_its_end_at_the_start_of_the_line(shell):
    assert ran(shell, steps.join(["echo a", "echo @'\nb\n'@", "echo c"], "pwsh")) == ["a", "b", "c"]


def test_joined_for_cmd_and_nushell():
    assert steps.join(["a", "b & c", "d 2>&1"], "cmd") == "a && (b & c) && d 2>&1"
    assert steps.join(["a", "b"], "nu") == "a\nb"
    assert steps.join(["a"], "pwsh") == "a"


def test_a_script_is_read_shown_and_written_back(hub_home):
    path = hub_home / "recipes" / "mine.yaml"
    path.write_text(SCRIPT, encoding="utf-8")
    script = by_id(load(), "deploy")
    assert script.is_script and script.steps_for("zsh") == ["git pull origin {{branch}}", "npm run build"]
    assert script.preview("bash") == "git pull origin {{branch}} → npm run build"
    assert script.render("pwsh", {"branch": "dev"}) == "git pull origin dev\nif ($?) {\n  npm run build\n}"
    assert script.render("bash") == "git pull origin main &&\nnpm run build"
    assert main(["verify", "deploy", "--shell", "pwsh"]) == 0
    assert path.read_text(encoding="utf-8").startswith(f"format: {FORMAT}\n")
    assert by_id(load(), "deploy").steps == script.steps
    assert main(["check"]) == 0


def test_a_spelling_replaced_after_it_was_read_is_no_longer_a_script():
    script = parse(SCRIPT)[0]
    script.variants["pwsh"] = "other"
    assert script.steps_for("pwsh") == [] and script.preview("pwsh") == "other"
    assert script.to_dict()["variants"]["pwsh"] == "other"


def test_what_is_not_a_step_is_refused():
    with pytest.raises(StoreError, match="a step must be a command"):
        parse("- {id: x, intent: y, variants: {bash: [{echo a: b}]}}")
    found = problems(parse("- {id: x, intent: y, variants: {any: [a, b]}}"))
    assert len(found) == 1 and "a script needs a shell" in found[0]


def test_numbers_and_ranges():
    assert chosen("3 5-7, 1", 7) == [3, 5, 6, 7, 1]
    for wrong in ("0", "8", "5-3", "a", "", "6-8"):
        assert chosen(wrong, 7) is None


def answers(monkeypatch, *lines):
    monkeypatch.setattr("sys.stdin", io.StringIO("\n".join(lines) + "\n"))


@pytest.fixture
def typed(tmp_path):
    file = tmp_path / "ConsoleHost_history.txt"
    file.write_text("cd C:\\site\nhub script\ngit pull\ncat ./a.txt\nset TOKEN=ghp_" + "a1B2" * 9
                    + "\nls\ncopy ./a.txt D:\\out\ngit pull\n", encoding="utf-8")
    return ["--history-file", str(file)]


def test_commands_already_run_become_a_script(hub_home, typed, monkeypatch, capsys):
    # 1 cd, 2 cat, 3 ls, 4 copy, 5 git pull: once each, where it was last run, without the hub and the secret
    answers(monkeypatch, "9", "5 2 4", "file", "-", "Copier le fichier", "", "n", "y")
    assert main(["script", *typed]) == 0
    said = capsys.readouterr()
    assert "  5  git pull\n" in said.err and "ghp_" not in said.err and "hub script" not in said.err
    assert "numbers from 1 to 5" in said.err and "1. git pull" in said.err
    script = by_id(load(), "copier-le-fichier")
    assert script.steps == {"pwsh": ["git pull", "cat {{file}}", "copy {{file}} D:\\out"]}
    assert script.params == {"file": {"default": "./a.txt", "quote": True}} and script.tags == ["script"]
    assert main(["script", "--list"]) == 0
    assert "[pwsh] git pull → cat {{file}} → copy" in capsys.readouterr().out
    monkeypatch.setattr("sys.stdin", io.StringIO("1\nb.txt\n"))
    assert main(["pick", "--shell", "pwsh", "--query=copier fichier"]) == 0
    assert capsys.readouterr().out.splitlines()[2] == "  cat b.txt"


def test_a_script_that_is_not_confirmed_leaves_nothing(hub_home, typed, monkeypatch):
    before = [r.id for r in load()]
    answers(monkeypatch, "")
    assert main(["script", *typed]) == 1
    answers(monkeypatch, "1 5", "-", "Rien", "", "", "n")
    assert main(["script", *typed]) == 1
    assert main(["script", "zz-no-such-word", *typed]) == 2
    assert [r.id for r in load()] == before and main(["script", "--list"]) == 1


def test_a_script_of_what_ran_in_a_session(hub_home, tmp_path, monkeypatch, capsys):
    from shell_hub.sessions.outputs import Outputs, outputs_file

    monkeypatch.setenv("HUB_SESSIONS", str(tmp_path / "sessions"))
    now = time.time()
    with closing(Outputs(outputs_file())) as outputs:
        for command, code, agent in (("make all", 0, ""), ("make tset", 2, ""), ("rm x", 0, "claude-code"),
                                     ("make test", 0, "")):
            outputs.finish(outputs.start("work", "s1", command, "/x", now, agent), now, code)
    answers(monkeypatch, "1-2", "Construire et tester", "tout", "", "y")
    assert main(["script", "--session", "work", "--shell", "bash"]) == 0
    assert by_id(load(), "tout").steps == {"bash": ["make all", "make test"]}
