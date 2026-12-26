import importlib
import pkgutil

import pytest

from shell_hub import commands
from shell_hub.cli import build_parser, main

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
