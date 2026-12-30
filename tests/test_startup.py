"""What a new terminal and each command wait for: the scripts kept as files, and the modules loaded."""

import pkgutil
import subprocess
import sys

import pytest

from shell_hub import commands, scripts
from shell_hub.cli import _parser_for, build_parser, main

NAMES = [m.name.replace("_", "-") for m in pkgutil.iter_modules(commands.__path__) if not m.name.startswith("_")]


def loaded_by(*line):
    code = ("import sys\nfrom shell_hub.cli import main\n"
            f"try:\n    main({list(line)!r})\nexcept SystemExit:\n    pass\n"
            "print('\\n' + ' '.join(sys.modules))")
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", check=True)
    return set(done.stdout.splitlines()[-1].split())


@pytest.mark.parametrize("line", [("--version",), ("shell-init", "pwsh")])
def test_what_needs_no_recipe_loads_no_yaml(line):
    assert not {"yaml", "shell_hub.store"} & loaded_by(*line)


def test_a_command_loads_no_other(hub_home):
    found = {name for name in loaded_by("find", "port") if name.startswith("shell_hub.commands.")}
    assert found == {"shell_hub.commands.find", "shell_hub.commands._common"}


@pytest.mark.parametrize("line", [[name, "--help"] for name in NAMES] + [
    ["find", "--no-such-option"], ["keys", "no-such-place"], ["pick", "one", "two"], ["--version"]])
def test_a_command_loaded_alone_says_the_same(line, capsys):
    said = []
    for parser in (_parser_for(line), build_parser()):
        with pytest.raises(SystemExit) as stop:
            parser.parse_args(line)
        said.append((stop.value.code, capsys.readouterr()))
    assert said[0] == said[1]


@pytest.mark.parametrize("name", ["no-such-command", "shell_init", "-common", "_common"])
def test_an_unknown_command_lists_them_all(name, capsys):
    with pytest.raises(SystemExit) as stop:
        main([name])
    assert stop.value.code == 2
    assert "shell-init" in capsys.readouterr().err


def test_init_writes_the_scripts_as_they_are(hub_home):
    assert sorted(p.name for p in scripts.folder().iterdir()) == sorted(scripts.NAMES)
    for name in scripts.NAMES:
        assert (scripts.folder() / name).read_bytes() == scripts.shipped(name)


@pytest.mark.parametrize("name", scripts.NAMES)
def test_a_script_read_as_a_file_is_plain_ascii(name):
    # Windows PowerShell 5.1 reads a file without a BOM in the code page of Windows.
    assert scripts.shipped(name).isascii()


def test_a_pick_brings_the_scripts_up_to_date(hub_home):
    old, gone = scripts.folder() / "hub.ps1", scripts.folder() / "hub.fish"
    old.write_text("# the version before\n", encoding="utf-8")
    gone.unlink()
    main(["pick", "--shell", "bash", "--query", "zzqqxx"])
    assert old.read_bytes() == scripts.shipped("hub.ps1")
    assert not gone.exists()  # only `hub init` adds one


def test_scripts_that_cannot_be_written_do_not_stop_a_pick(hub_home, monkeypatch):
    (scripts.folder() / "hub.ps1").write_text("# the version before\n", encoding="utf-8")

    def refused(*args):
        raise PermissionError

    monkeypatch.setattr(scripts, "_write", refused)
    assert main(["pick", "--shell", "bash", "--query", "zzqqxx"]) == 1
