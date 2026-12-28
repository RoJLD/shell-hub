import json

import pytest

from shell_hub.cli import main
from shell_hub.commands import keys


@pytest.mark.parametrize(("found", "program"), [("C:\\pwsh.exe", "pwsh.exe"), (None, "powershell.exe")])
def test_windows_terminal_opens_a_tab_on_the_picker(capsys, monkeypatch, found, program):
    monkeypatch.setattr(keys.shutil, "which", lambda name: found)
    assert main(["keys", "windows-terminal"]) == 0
    out, err = capsys.readouterr()
    entry = json.loads(out)
    assert entry["keys"] == "ctrl+shift+g" and entry["command"]["action"] == "newTab"
    line = entry["command"]["commandline"]
    assert line.startswith(program + " ") and "-NoExit" in line
    assert "-NoProfile" not in line  # the tab stays open: it must be the shell the user knows
    assert "settings.json" in err
    # the script the tab runs is one the hub prints
    assert main(line.partition("& hub ")[2].partition(" |")[0].split()) == 0
    assert "hub pick --shell pwsh" in capsys.readouterr().out


def test_vscode_gives_ctrl_g_back_to_the_shell(capsys):
    assert main(["keys", "vscode"]) == 0
    out, err = capsys.readouterr()
    entries = {entry["key"]: entry for entry in json.loads(out)}
    assert entries["ctrl+g"]["args"] == {"text": "\x07"}
    assert entries["ctrl+alt+g"]["command"].endswith("goToRecentDirectory")
    assert all(entry["when"] == "terminalFocus" for entry in entries.values())  # the editor keeps its own Ctrl+G
    assert "Keyboard Shortcuts" in err
