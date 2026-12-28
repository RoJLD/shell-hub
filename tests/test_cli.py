import importlib
import pkgutil
import subprocess
import sys

import pytest
from helpers import by_id

from shell_hub import commands
from shell_hub.cli import build_parser, main
from shell_hub.store import load

NAMES = sorted(m.name for m in pkgutil.iter_modules(commands.__path__) if not m.name.startswith("_"))


def test_every_command_module_registers_itself():
    parser = build_parser()
    choices = next(a.choices for a in parser._actions if getattr(a, "choices", None))
    assert sorted(choices) == sorted(n.replace("_", "-") for n in NAMES)
    for name in NAMES:
        assert hasattr(importlib.import_module(f"shell_hub.commands.{name}"), "register")


@pytest.mark.parametrize("name", NAMES)
def test_every_command_has_help(name, capsys):
    with pytest.raises(SystemExit) as stop:
        main([name.replace("_", "-"), "--help"])
    assert stop.value.code == 0
    assert "usage: hub" in capsys.readouterr().out


def test_hub_alone_shows_the_help(capsys):
    assert main([]) == 0
    assert "usage: hub" in capsys.readouterr().out


def test_ctrl_c_ends_without_a_traceback(hub_home, monkeypatch):
    def interrupted(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr("shell_hub.commands.find.load_checked", interrupted)
    assert main(["find", "port"]) == 130


def test_a_reader_that_leaves_early_is_not_an_error(hub_home):
    # What `hub find | head -1` does: the pipe is closed before everything is written.
    process = subprocess.Popen([sys.executable, "-m", "shell_hub.cli", "find", "--all"], stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE)
    process.stdout.close()
    said = process.stderr.read().decode()
    process.stderr.close()
    process.wait(timeout=30)
    assert "Traceback" not in said and "Exception ignored" not in said


def test_a_store_that_cannot_be_written_is_a_message(tmp_path, monkeypatch, capsys):
    (tmp_path / "file").write_text("", encoding="utf-8")
    monkeypatch.setenv("HUB_HOME", str(tmp_path / "file"))
    assert main(["add", "mine", "Say hello", "--any", "echo hello"]) == 2
    assert capsys.readouterr().err.startswith("hub: ")


def test_an_unknown_hub_shell_is_refused(hub_home, monkeypatch, capsys):
    monkeypatch.setenv("HUB_SHELL", "foo")
    assert main(["find", "port"]) == 2
    assert "HUB_SHELL is foo: use one of bash, cmd" in capsys.readouterr().err


@pytest.mark.parametrize("typed, close", [("port-lisen", "port-listen"), ("kill", "kill-pid"), ("zzqqxx", None)])
def test_an_unknown_id_names_the_close_ones(hub_home, capsys, typed, close):
    assert main(["show", typed]) == 2
    said = capsys.readouterr().err
    assert (close in said) if close else said == f"hub: no recipe with id {typed}\n"


def test_find_says_when_nothing_matches(hub_home, capsys):
    capsys.readouterr()
    assert main(["find", "zzqqxx", "--shell", "bash"]) == 1
    said = capsys.readouterr()
    assert said.out == "" and said.err == "nothing matches « zzqqxx » for bash\n"
    assert main(["add", "only-cmd", "Zzqqxx words", "--cmd", "ver"]) == 0
    capsys.readouterr()
    assert main(["find", "zzqqxx", "--shell", "bash"]) == 1
    assert "--all shows 1 for other shells" in capsys.readouterr().err


@pytest.mark.parametrize("options, danger, said", [
    ([], True, True), (["--no-danger"], False, False), (["--danger"], True, False),
])
def test_add_guesses_the_danger_and_says_so(hub_home, capsys, options, danger, said):
    assert main(["add", "wipe", "Vider build", "--bash", "rm -rf build", *options]) == 0
    assert ("--no-danger" in capsys.readouterr().err) is said
    assert by_id(load(), "wipe").danger is danger


def test_add_leaves_a_harmless_command_alone(hub_home, capsys):
    assert main(["add", "look", "Regarder", "--bash", "ls"]) == 0
    assert capsys.readouterr().err == ""
    assert by_id(load(), "look").danger is False


@pytest.mark.parametrize("value", ["0", "-5", "many"])
def test_history_recent_takes_a_number_above_0(hub_home, value, capsys):
    with pytest.raises(SystemExit):
        main(["history", "--recent", value])
    assert "is not a number above 0" in capsys.readouterr().err
