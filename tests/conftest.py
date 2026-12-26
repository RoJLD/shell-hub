import pytest


@pytest.fixture(autouse=True)
def english(monkeypatch):
    """The tests read the English texts, whatever HUB_LANG says on this machine."""
    monkeypatch.delenv("HUB_LANG", raising=False)


@pytest.fixture
def hub_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HUB_HOME", str(tmp_path))
    monkeypatch.setenv("HUB_NO_TTY", "1")
    monkeypatch.delenv("HUB_SHELL", raising=False)
    from shell_hub.cli import main

    assert main(["init"]) == 0
    return tmp_path
