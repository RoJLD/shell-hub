import json
import subprocess
from importlib import metadata

import pytest

from shell_hub import __version__
from shell_hub.cli import main
from shell_hub.commands import update


@pytest.fixture
def ran(monkeypatch):
    """The commands hub update starts, none of them for real."""
    calls = []

    def run(command, **_):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(update.subprocess, "run", run)
    monkeypatch.setattr(update, "installed_with", lambda: "pip")
    monkeypatch.setattr(update, "windows", lambda: False)
    return calls


def answers(monkeypatch, release=None, on_main=None):
    pages = {update.LATEST: release and json.dumps({"tag_name": release}),
             update.ON_MAIN: on_main and f'__version__ = "{on_main}"\n'}
    monkeypatch.setattr(update, "fetch", pages.__getitem__)


def test_a_newer_release_is_installed(ran, monkeypatch, capsys):
    answers(monkeypatch, release="v99.0.0")
    assert main(["update"]) == 0
    assert ran[0][-1].endswith("/releases/download/v99.0.0/shell_hub-99.0.0-py3-none-any.whl")
    assert "hub 99.0.0 is installed" in capsys.readouterr().out


@pytest.mark.parametrize("version", ["0.0.9", __version__])
def test_nothing_is_done_when_up_to_date(ran, monkeypatch, capsys, version):
    answers(monkeypatch, release=f"v{version}")
    assert main(["update"]) == 0
    assert not ran and "up to date" in capsys.readouterr().out


def test_versions_are_compared_as_numbers():
    assert update._number("0.10.0") > update._number("0.9.9")


def test_main_is_used_while_there_is_no_release(ran, monkeypatch):
    answers(monkeypatch, on_main="99.0.0")
    assert main(["update"]) == 0
    assert ran[0][-1].endswith("/archive/refs/heads/main.zip")


def test_an_unexpected_release_name_is_refused(ran, monkeypatch, capsys):
    answers(monkeypatch, release="v1.0.0/../../evil")
    assert main(["update"]) == 2
    assert not ran and "unexpected name" in capsys.readouterr().err


def test_check_installs_nothing(ran, monkeypatch, capsys):
    answers(monkeypatch, release="v99.0.0")
    assert main(["update", "--check"]) == 0
    out = capsys.readouterr().out
    assert not ran and "99.0.0 is available" in out and "install" in out


def test_a_working_folder_is_left_alone(ran, monkeypatch, capsys):
    answers(monkeypatch, release="v99.0.0")
    monkeypatch.setattr(update, "installed_with", lambda: "source")
    assert main(["update"]) == 2
    assert not ran and "git pull" in capsys.readouterr().err


@pytest.mark.parametrize("how, first", [("pipx", ["pipx", "install", "--force"]),
                                        ("uv", ["uv", "tool", "install", "--force"])])
def test_pipx_and_uv_update_what_they_installed(ran, monkeypatch, how, first):
    answers(monkeypatch, release="v99.0.0")
    monkeypatch.setattr(update, "installed_with", lambda: how)
    assert main(["update"]) == 0
    assert ran[0][:len(first)] == first and "shell-hub" in ran[0][-1]


def test_on_windows_the_update_waits_for_hub_to_end(ran, monkeypatch, capsys, tmp_path):
    answers(monkeypatch, release="v99.0.0")
    monkeypatch.setattr(update, "windows", lambda: True)
    monkeypatch.setattr(update.tempfile, "mkdtemp", lambda prefix: str(tmp_path))
    opened = []
    monkeypatch.setattr(update.subprocess, "Popen", lambda command, **_: opened.append(command))
    monkeypatch.setattr(update.sys, "executable", r"C:\100%\python.exe")
    assert main(["update"]) == 0
    script = (tmp_path / "update.cmd").read_text(encoding="utf-8")
    assert not ran and opened == [["cmd", "/d", "/c", str(tmp_path / "update.cmd")]]
    assert script.index("ping") < script.index(r"C:\100%%\python.exe -m pip install --upgrade https://")
    assert "paste this line" in capsys.readouterr().out


def test_a_failed_install_is_reported(monkeypatch, capsys):
    answers(monkeypatch, release="v99.0.0")
    monkeypatch.setattr(update, "installed_with", lambda: "pip")
    monkeypatch.setattr(update, "windows", lambda: False)
    monkeypatch.setattr(update.subprocess, "run", lambda c, **_: subprocess.CompletedProcess(c, 1))
    assert main(["update"]) == 2
    captured = capsys.readouterr()
    assert "update failed" in captured.err and "is installed. " not in captured.out


def test_no_network_is_said_plainly(monkeypatch, capsys):
    def refuse(*_, **__):
        raise OSError("no route")

    monkeypatch.setattr(update.urllib.request, "urlopen", refuse)
    assert main(["update"]) == 2
    assert "cannot look for a new version" in capsys.readouterr().err


@pytest.mark.parametrize("name, how", [("pipx_metadata.json", "pipx"), ("uv-receipt.toml", "uv"), (None, "pip")])
def test_the_installer_is_recognised(tmp_path, monkeypatch, name, how):
    class Wheel:
        def read_text(self, _):
            return None

    monkeypatch.setattr(metadata, "distribution", lambda _: Wheel())
    monkeypatch.setattr(update.sys, "prefix", str(tmp_path))
    if name:
        (tmp_path / name).write_text("", encoding="utf-8")
    assert update.installed_with() == how
