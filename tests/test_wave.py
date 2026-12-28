import json

from shell_hub.cli import main


def test_the_button_is_json_and_nothing_else_is_on_stdout(capsys):
    assert main(["wave"]) == 0
    out, err = capsys.readouterr()
    meta = json.loads(out)["hub"]["blockdef"]["meta"]
    assert meta["view"] == "term" and meta["controller"] == "shell"
    assert "wsh editconfig widgets.json" in err
    # the script the button runs is one the hub prints
    line = meta["cmd:initscript.pwsh"]
    command = line.partition("& hub ")[2].partition(" |")[0].split()
    assert main(command) == 0
    script = capsys.readouterr().out
    assert "hub pick --shell pwsh" in script
    assert "cmd:initscript.pwsh=null" in script  # forgets itself, by the name the button gave it
