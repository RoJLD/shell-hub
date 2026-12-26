

from shell_hub.cli import main


def test_doctor_reports_without_changing(hub_home, capsys, monkeypatch):
    monkeypatch.setenv("HUB_TRANSLATOR", "ollama run some-model")
    assert main(["doctor", "--shell", "cmd"]) == 0
    out = capsys.readouterr().out
    assert "37 recipes" in out and "for cmd" in out and "ollama run some-model" in out
    assert "stdin and stderr are used" in out
    assert "installed with" in out
