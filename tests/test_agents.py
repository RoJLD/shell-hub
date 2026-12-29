"""hub agents, against a stand-in for `claude agents --json`. Its answers are shaped as those of Claude Code 2.1.358."""

import json
import os
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest

from shell_hub import agents, notice
from shell_hub.cli import main
from shell_hub.commands import agents as command

NOW = time.time()


def entry(**given):
    return {"cwd": "/work/shop", "kind": "interactive", "startedAt": int((NOW - 300) * 1000), **given}


@pytest.fixture
def claude(tmp_path, monkeypatch):
    """Put a `claude` first on the PATH; give it what it must print, its exit code and its errors."""
    folder = tmp_path / "bin"
    folder.mkdir()
    script = folder / "fake.py"
    if os.name == "nt":
        (folder / "claude.cmd").write_text(f'@"{sys.executable}" "{script}" %*\n', encoding="utf-8")
    else:
        (folder / "claude").write_text(f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n', encoding="utf-8")
        (folder / "claude").chmod(0o755)
    monkeypatch.setenv("PATH", str(folder) + os.pathsep + os.environ["PATH"])
    monkeypatch.setenv("HUB_SESSIONS", str(tmp_path / "sessions"))

    def says(answer, code=0, error=""):
        text = answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False)
        script.write_text(
            "import sys\nassert sys.argv[1:] == ['agents', '--json', '--all'], sys.argv\n"
            f"sys.stdout.buffer.write({text!r}.encode())\nsys.stderr.write({error!r})\nsys.exit({code})\n",
            encoding="utf-8")

    return says


@pytest.mark.parametrize("given, state", [
    ({"pid": 1, "status": "busy"}, "working"),
    ({"pid": 1, "status": "idle"}, "idle"),
    ({"pid": 1, "status": "waiting"}, "waiting"),
    ({"kind": "background", "state": "working", "status": "waiting", "pid": 1}, "waiting"),
    ({"kind": "background", "state": "working", "status": "idle", "pid": 1}, "working"),
    ({"kind": "background", "state": "blocked"}, "waiting"),
    ({"kind": "background", "state": "done", "status": "idle", "pid": 1}, "done"),
    ({"kind": "background", "state": "failed"}, "failed"),
    ({"kind": "background", "state": "stopped"}, "stopped"),
    ({"kind": "background", "state": "a new word"}, "a new word"),
])
def test_the_states_of_claude_code(given, state):
    assert agents.parse(json.dumps([entry(**given)]))[0].state == state


def test_who_waits_comes_first_with_how_to_reach_it(claude, capsys):
    claude([
        entry(pid=11, sessionId="a", name="tidy-up", status="busy"),
        entry(sessionId="b", id="7c5d", name="fix the café", kind="background", state="done"),
        entry(pid=12, sessionId="c", id="9e1f", name="deploy", kind="background", state="blocked", status="waiting",
              waitingFor="permission prompt"),
    ])
    assert main(["agents"]) == 0
    first, second, third = capsys.readouterr().out.splitlines()
    assert first == "waits for you: a permission  deploy        5 min  /work/shop  claude attach 9e1f"
    assert second.startswith("working ") and second.endswith("/work/shop")
    assert third.startswith("finished ") and "fix the café" in third and third.endswith("claude attach 7c5d")


def test_the_project_is_the_git_repo_of_the_folder(claude, capsys, tmp_path):
    (tmp_path / "shop" / ".git").mkdir(parents=True)
    (tmp_path / "shop" / "src").mkdir()
    claude([entry(pid=1, status="idle", cwd=str(tmp_path / "shop" / "src"))])
    assert main(["agents", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["project"] == "shop"


def test_an_agent_that_ended_long_ago_is_only_counted(claude, capsys):
    days_ago = int((NOW - 3 * 86400) * 1000)
    claude([entry(id="old1", kind="background", state="failed", startedAt=days_ago),
            entry(id="asks", kind="background", state="blocked", startedAt=days_ago)])
    main(["agents"])
    out = capsys.readouterr().out
    assert "claude attach asks" in out and "old1" not in out and "1 older ones have ended" in out
    main(["agents", "--all"])
    out = capsys.readouterr().out
    assert "claude attach old1" in out and "older" not in out


def test_no_agent(claude, capsys):
    claude([])
    assert main(["agents"]) == 0
    assert capsys.readouterr().out == "no agent is running\n"


def test_a_name_cannot_act_on_the_terminal(claude, capsys):
    claude([entry(pid=1, status="busy", name="a\x1b]0;owned\x07\nb")])
    main(["agents"])
    out = capsys.readouterr().out
    assert "\x1b" not in out and "\x07" not in out and out.count("\n") == 1


def test_an_old_claude_code_is_told_apart(claude, capsys):
    claude("", code=1, error="\nerror: unknown option '--json'\n")
    assert main(["agents"]) == 2
    err = capsys.readouterr().err
    assert "claude update" in err and "unknown option '--json'" in err


@pytest.mark.parametrize("answer", ["Welcome!", "{\"a\": 1}", "[1]", "null"])
def test_an_answer_that_is_not_the_list(claude, capsys, answer):
    claude(answer)
    assert main(["agents"]) == 2
    assert "was not understood" in capsys.readouterr().err


def test_without_claude_code(monkeypatch, capsys, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))
    assert main(["agents"]) == 2
    assert "Claude Code was not found" in capsys.readouterr().err


def test_watch_tells_once_when_an_agent_begins_to_wait(claude, capsys, monkeypatch):
    working = entry(pid=1, sessionId="a", name="tidy-up", status="busy")
    waiting = {**working, "status": "waiting", "waitingFor": "input needed"}
    already = entry(pid=2, sessionId="b", name="earlier", status="waiting")
    looks = iter([[waiting, already], [waiting, already], "broken", [waiting, already], [already], [waiting, already]])
    told = []

    def pause(_):
        answer = next(looks, None)
        if answer is None:
            raise KeyboardInterrupt
        claude(answer)

    claude([working, already])
    # Its own sleep alone: subprocess sleeps too, while a program that said all takes a moment to end.
    monkeypatch.setattr(command, "time", SimpleNamespace(time=time.time, sleep=pause))
    monkeypatch.setattr(command, "notify", lambda title, text: told.append((title, text)))
    assert main(["agents", "--watch"]) == 0
    assert told == [("tidy-up waits for you", "an answer - /work/shop")] * 2  # it left the list in between
    out = capsys.readouterr().out
    assert "\x1b" not in out  # not a terminal
    assert "was not understood" in out


@pytest.mark.skipif(sys.platform != "win32", reason="sessions are for Windows")
def test_the_session_an_agent_runs_in(claude, capsys, tmp_path):
    from shell_hub.sessions.places import State, write_state

    (tmp_path / "sessions").mkdir()
    write_state("build", State(id="1", shell="pwsh", command=["pwsh"], folder="C:\\", venv="", started=NOW, address="",
                               key="", holder=os.getpid()))
    # An agent two steps below the process that holds the session, as claude.exe below a shell.
    inner = "import os, time; print(os.getpid(), flush=True); time.sleep(60)"
    outer = f"import subprocess, sys; subprocess.run([sys.executable, '-c', {inner!r}])"
    shell = subprocess.Popen([sys.executable, "-c", outer], stdout=subprocess.PIPE, text=True)
    pid = int(shell.stdout.readline())
    try:
        claude([entry(pid=pid, status="idle"), entry(pid=pid, status="busy", kind="background", id="far")])
        assert main(["agents"]) == 0
        background, here = capsys.readouterr().out.splitlines()
        assert here.endswith("hub sessions open build")
        assert background.endswith("claude attach far")
    finally:
        os.kill(pid, 9)
        shell.wait(30)


@pytest.mark.skipif(sys.platform != "win32" or not os.environ.get("CI"), reason="shows a real Windows notification")
def test_a_windows_notification():
    process = notice.notify("tidy-up <&> waits", "a \"permission\" $env:PATH - café")
    assert process and process.wait(60) == 0


@pytest.mark.skipif(sys.platform == "win32", reason="notify-send is for Linux")
def test_a_linux_notification(tmp_path, monkeypatch):
    seen = tmp_path / "seen"
    tool = tmp_path / "notify-send"
    tool.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" > "{seen}"\n', encoding="utf-8")
    tool.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    assert notice.notify("-x waits", "why").wait(10) == 0
    assert seen.read_text(encoding="utf-8").splitlines() == ["--app-name=hub", "--", "-x waits", "why"]


def test_no_notification_tool(tmp_path, monkeypatch):
    monkeypatch.setattr(notice.sys, "platform", "linux")
    monkeypatch.setenv("PATH", str(tmp_path))
    assert notice.notify("a", "b") is None
