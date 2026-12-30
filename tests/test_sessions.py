"""Sessions, the part that needs no Windows. The rest is in test_sessions_windows.py."""

import base64
import json
import sys

import pytest

from shell_hub.cli import main
from shell_hub.commands import sessions
from shell_hub.errors import StoreError
from shell_hub.sessions import places, shells
from shell_hub.sessions.replay import Answering, Replay


def said(folder, venv="", mark="m4rk"):
    parts = (base64.b64encode(text.encode()).decode() for text in (folder, venv))
    return f"\x1b]7733;{mark};{';'.join(parts)}\x07".encode()


def test_the_folder_is_read_wherever_the_output_is_cut():
    drawn = b"some text\r\n" + said("C:\\là bas", "C:\\env") + b"PS C:\\> "
    for cut in range(len(drawn)):
        reports = shells.Reports("m4rk")
        found = [reports.feed(drawn[:cut]), reports.feed(drawn[cut:]), reports.feed(b"more")]
        assert [each for each in found if each] == [("C:\\là bas", "C:\\env")], cut


def test_the_last_folder_wins():
    assert shells.Reports("m4rk").feed(said("/a") + b"x" + said("/b")) == ("/b", "")


@pytest.mark.parametrize("drawn", [
    said("C:\\trap", mark="guess"),
    b"\x1b]7733;m4rk;not base64 at all;\x07",
    b"\x1b]7733;m4rk;abc;\x07",
    b"\x1b]7733;m4rk;/w==;\x07",  # not UTF-8
])
def test_a_folder_said_by_something_else_is_ignored(drawn):
    assert shells.Reports("m4rk").feed(drawn) is None


def test_an_endless_report_is_not_kept_for_ever():
    reports = shells.Reports("m4rk")
    reports.feed(b"\x1b]7733;m4rk;")
    for _ in range(300):
        reports.feed(b"A" * 1000)
    assert len(reports._tail) < 200_000


@pytest.mark.parametrize("name", ["", "a b", "a/b", "..", "a" * 65, "nul", "COM1"])
def test_names_that_are_refused(name):
    with pytest.raises(StoreError):
        places.checked(name)


@pytest.mark.parametrize("folder, name", [
    ("/work/shell-hub", "shell-hub"), ("/work/my project.v2", "my-project-v2"), ("/", "main"), ("/work/con", "main"),
    ("/work/été", "été"),
])
def test_the_name_of_a_folder(folder, name):
    assert places.name_for(folder) == name
    places.checked(name)


def a_state(**changed):
    given = {"id": "1", "shell": "pwsh", "command": ["pwsh"], "folder": "/là", "venv": "", "started": 1.5,
             "address": "", "key": "00", "holder": 3, **changed}
    return places.State(**given)


def test_a_state_comes_back_as_written(tmp_path, monkeypatch):
    monkeypatch.setenv("HUB_SESSIONS", str(tmp_path))
    places.write_state("work", a_state())
    places.write_state("work", a_state(folder="/ici"))
    assert places.read_state("work") == a_state(folder="/ici")
    assert places.names() == ["work"]
    assert [path.name for path in tmp_path.iterdir()] == ["work.json"]
    places.forget("work")
    places.forget("work")
    assert places.read_state("work") is None


@pytest.mark.parametrize("held", ["", "{}", "[]", "\0\0\0"])
def test_a_damaged_state_is_named(tmp_path, monkeypatch, held):
    monkeypatch.setenv("HUB_SESSIONS", str(tmp_path))
    (tmp_path / "work.json").write_text(held)
    with pytest.raises(StoreError, match="work.json is damaged"):
        places.read_state("work")


def test_only_the_holder_of_the_mark_is_told_and_wsl_finds_the_script(monkeypatch):
    monkeypatch.setenv("WSLENV", "MINE/p")
    given = shells.environment("wsl", "m4rk", "/home/me/a b", "")
    assert given["WSLENV"].startswith("MINE/p:HUB_SESSION_SCRIPT/up:")
    assert given["HUB_SESSION_FOLDER"] == "/home/me/a b"
    assert shells.environment("wsl", "m4rk", "C:\\work", "")["HUB_SESSION_FOLDER"] == ""
    assert shells.environment("", "m4rk", "C:\\work", "") == {}
    assert shells.dressed("", ["vim", "x"]) == ["vim", "x"]


def test_what_was_drawn_comes_back_without_its_questions():
    replay = Replay()
    replay.add(b"\x1b[c\x1b[6nhello\r\n")
    assert replay.bytes() == b"hello\r\n"


def test_a_long_output_keeps_its_end_and_its_modes():
    replay = Replay(limit=1000)
    replay.add(b"\x1b[?2004h")
    for number in range(500):
        replay.add(b"line %d\r\n" % number)
    kept = replay.bytes()
    assert kept.startswith(b"\x1b[?2004hline ") and kept.endswith(b"line 499\r\n")
    assert len(kept) < 2100


def test_a_question_cut_in_two_is_answered():
    answering = Answering()
    assert answering.answers(b"x\x1b[") == b""
    assert answering.answers(b"6n") == b"\x1b[1;1R"


@pytest.mark.skipif(sys.platform == "win32", reason="there it works")
def test_elsewhere_it_says_so(capsys):
    assert main(["sessions"]) == 2
    assert "tmux" in capsys.readouterr().err


def test_the_session_process_does_not_need_yaml():
    """It would keep a file of the installed hub open, and an update could not replace it."""
    import subprocess

    code = ("import sys; sys.modules['yaml'] = None\n"
            "import shell_hub.sessions.places, shell_hub.sessions.shells, shell_hub.sessions.record\n"
            "if sys.platform == 'win32': import shell_hub.sessions.holder")
    subprocess.run([sys.executable, "-c", code], check=True)


@pytest.mark.skipif(sys.platform != "win32", reason="the session process is for Windows")
@pytest.mark.parametrize("shell, code, asked, stays", [
    ("ssh", 255, False, True), ("ssh", 0xFFFFFFFF, False, True), ("ssh", 255, True, False), ("ssh", 0, False, False), ("pwsh", 255, False, False),
])
def test_a_lost_server_is_not_an_ended_session(shell, code, asked, stays):
    from shell_hub.sessions.holder import lost_not_ended

    assert lost_not_ended(shell, code, asked, stopping=False) is stays


def test_the_list_for_another_program(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HUB_SESSIONS", str(tmp_path))
    for words in (["--json"], ["list", "--json"], ["--json", "list"]):
        assert main(["sessions", *words]) == 0
        assert json.loads(capsys.readouterr().out) == []
    with pytest.raises(SystemExit):
        main(["sessions", "list", "--json", "--ssh", "server"])


def test_a_session_for_another_program_does_not_give_its_key(tmp_path, monkeypatch):
    monkeypatch.setenv("HUB_SESSIONS", str(tmp_path))
    monkeypatch.setattr(sessions.sys, "platform", "win32")
    monkeypatch.setattr(sessions, "_status", lambda state: ("waiting", ""))
    places.write_state("far", a_state(shell="ssh", command=["ssh", "-t", "--", "me@server", "script"], key="5ec2e7"))
    places.write_state("work", a_state())
    (tmp_path / "torn.json").write_text("{", encoding="utf-8")
    far, torn, work = sessions._as_json()
    assert far == {"name": "far", "state": "waiting", "problem": "", "shell": "ssh", "folder": "", "host": "me@server",
                   "started": 1.5, "agent": "", "lot": None}
    assert torn["state"] == "error" and "torn.json" in torn["problem"]
    assert work["folder"] == "/là" and work["host"] == ""
