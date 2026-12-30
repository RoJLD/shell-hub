"""What agents ran. The events are shaped as those the hooks of Claude Code 2.1.358 get."""

import io
import json
import sqlite3
import sys
import time
from contextlib import closing
from types import SimpleNamespace

import pytest
from test_session_record import MARK, begun, end, run

from shell_hub import agent_log
from shell_hub.cli import main
from shell_hub.sessions.outputs import Outputs
from shell_hub.sessions.private import HIDDEN
from shell_hub.sessions.record import Recorder
from shell_hub.store import StoreError

TOKEN = "ghp_" + "a1B2" * 9


def ended(command, stdout="", **answer):
    return {"session_id": "s", "cwd": "/work/shop", "hook_event_name": "PostToolUse", "tool_name": "Bash",
            "tool_input": {"command": command, "description": "x"}, "tool_use_id": "toolu_1", "duration_ms": 2000,
            "tool_response": {"stdout": stdout, "stderr": "", "interrupted": False, "isImage": False, **answer}}


def failed(command, error):
    event = {**ended(command), "hook_event_name": "PostToolUseFailure", "error": error, "is_interrupt": False}
    del event["tool_response"]
    return event


@pytest.fixture
def path(tmp_path, monkeypatch):
    monkeypatch.setenv("HUB_SESSIONS", str(tmp_path / "sessions"))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    monkeypatch.delenv("HUB_OUTPUT_DAYS", raising=False)
    return tmp_path / "sessions" / "records" / "outputs.db"


@pytest.fixture
def kept(path):
    """Give these events to the hook; what is kept of the last, and its output."""

    def add(*events):
        for event in events:
            number = agent_log.add(json.dumps(event))
        with closing(Outputs(path)) as outputs:
            return outputs.get(number), outputs.lines(number)

    return add


def test_a_command_of_claude_code(kept):
    done, lines = kept(ended("npm test", "\x1b[32mok\x1b[0m\r\n10%\r100%\ndone\n"))
    assert (done.command, done.code, done.folder, done.agent) == ("npm test", 0, "/work/shop", "claude-code")
    assert 1.9 < done.ended - done.started < 2.1
    assert lines == ["ok", "100%", "done"]


def test_a_command_that_failed(kept):
    done, lines = kept(failed("make", "Exit code 2\nno rule"))
    assert (done.code, lines) == (2, ["no rule"])
    done, lines = kept(failed("make", "Command timed out"))
    assert (done.code, lines) == (None, ["Command timed out"])


@pytest.mark.parametrize("answer", [{"backgroundTaskId": "b1"}, {"returnCodeInterpretation": "No matches found"}])
def test_a_code_that_is_not_known_is_not_said_to_be_0(kept, answer):
    assert kept(ended("grep x y", **answer))[0].code is None


def test_secrets_are_left_out(kept, path):
    done, lines = kept(ended(f"curl -H 'Authorization: Bearer {TOKEN}' x", "hello"))
    assert (done.command, lines) == (HIDDEN, [HIDDEN])
    assert kept(ended("gh auth token", "whatever"))[1] == [HIDDEN]
    assert kept(ended("env", f"A=1\nGITHUB_TOKEN={TOKEN}\nB=2"))[1] == ["A=1", HIDDEN, "B=2"]
    assert TOKEN.encode() not in b"".join(p.read_bytes() for p in path.parent.iterdir())


def test_a_space_first_hides_nothing_of_an_agent(kept):
    assert kept(ended(" rm -r build"))[0].command == "rm -r build"


def test_what_is_not_kept(path, monkeypatch):
    assert agent_log.add(json.dumps({**ended("x"), "tool_name": "Edit"})) is None
    assert agent_log.add(json.dumps({**ended("x"), "hook_event_name": "PreToolUse"})) is None
    monkeypatch.setenv("HUB_OUTPUT_DAYS", "0")
    assert agent_log.add(json.dumps(ended("x"))) is None
    assert not path.exists()


@pytest.mark.parametrize("text", ["", "[]", "{}", '{"hook_event_name": "PostToolUse", "tool_name": "Bash"}'])
def test_the_hook_never_answers_2(path, monkeypatch, capsys, text):
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(buffer=io.BytesIO(text.encode())))
    assert main(["agent-log", "add"]) == 1  # 2 would speak to the agent
    out = capsys.readouterr()
    assert out.out == "" and "was not understood" in out.err


def test_old_commands_go_even_when_only_agents_run(kept, path, monkeypatch):
    monkeypatch.setattr(agent_log, "PURGE_EVERY", 2)
    with closing(Outputs(path)) as outputs:
        outputs.start("", "", "old", "", time.time() - 99 * 86400, "claude-code")
    kept(ended("new"))
    with closing(Outputs(path)) as outputs:
        assert [done.command for done in outputs.find()] == ["new"]


# --- hub output ---


def test_output_tells_the_person_and_the_agents_apart(kept, path, capsys):
    kept(ended("npm ci", "added"))
    assert main(["output"]) == 1
    assert "add --agents" in capsys.readouterr().err
    with closing(Outputs(path)) as outputs:
        outputs.finish(outputs.start("work", "1", "git status", "", time.time()), time.time(), 0)
    kept(ended("npm test", "passed"))
    main(["output"])
    out = capsys.readouterr().out
    assert "git status" in out and "npm" not in out
    main(["output", "--agents"])
    out = capsys.readouterr().out
    assert "git status" not in out and out.count("claude-code") == 2 and "npm ci" in out
    main(["output", "--last"])
    assert "git status" in capsys.readouterr().err
    main(["output", "--last", "--agents"])
    assert capsys.readouterr().out == "passed\n"


def test_a_command_erased_leaves_no_agent_behind(kept, path):
    number = kept(ended("x"), ended("y"))[0].id
    with closing(Outputs(path)) as outputs:
        outputs.forget(number)
        assert [done.command for done in outputs.find(agents=True)] == ["x"]
        outputs.forget()
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("select count(*) from ran_by").fetchone() == (0,)


def test_a_file_of_an_older_hub(path):
    with closing(Outputs(path)) as outputs:
        outputs.start("work", "1", "before", "", 1.0)
    with closing(sqlite3.connect(path)) as db:
        db.executescript("drop trigger forget_agent; drop table ran_by")
    with closing(Outputs(path)) as outputs:
        assert [(done.command, done.agent) for done in outputs.find(agents=False)] == [("before", "")]


# --- Typed by an agent in a session ---


@pytest.fixture
def recorded(path):
    def record_all(*steps):
        """Bytes the console draws, or the (agent, text) typed."""
        recorder = Recorder("work", "1", ["pwsh"], 80, 24, MARK, path=path)
        for step in steps:
            recorder.typed(*step) if isinstance(step, tuple) else recorder.feed(step)
        recorder.close()
        with closing(Outputs(path)) as outputs:
            return [(done.command, done.agent) for done in reversed(outputs.find())]

    return record_all


def test_the_command_an_agent_types(recorded):
    assert recorded(run("mine"), ("claude-code", "theirs\r"), run("theirs"), run("mine again")) == [
        ("mine", ""), ("theirs", "claude-code"), ("mine again", "")]


def test_an_answer_to_a_program_is_not_the_next_command(recorded):
    assert recorded(begun("npm init"), ("a", "yes\r"), end().encode(), run("mine")) == [("npm init", ""), ("mine", "")]


def test_a_command_typed_ahead(recorded):
    assert recorded(begun("sleep 1"), ("a", "ls\r"), end().encode(), run("ls")) == [("sleep 1", ""), ("ls", "a")]


def test_several_lines_at_once(recorded):
    assert recorded(("a", "one\rtwo\r"), run("one"), run("two"), run("one")) == [("one", "a"), ("two", "a"), ("one", "")]


def test_a_line_that_is_not_ended_starts_nothing(recorded):
    assert recorded(("a", "\x05\x15"), run("mine")) == [("mine", "")]


def test_an_agent_cannot_leave_the_log(recorded):
    untold = f"\x1b]7734;{MARK};n;0;before\x07\x1b]133;C;aid={MARK}\x07{end()}".encode()
    found = recorded(("a", " rm x\r"), run(" rm x"), ("a", " rm y\r"), untold, ("a", "hub output; rm z\r"),
                     run("hub output; rm z"), run(" mine"))
    assert found == [("rm x", "a"), ("rm y", "a"), ("hub output; rm z", "a")]


def test_the_name_of_an_agent_cannot_act_on_the_terminal(recorded):
    assert recorded(("a\x1b]0;b\x07\n", "x\r"), run("x")) == [("x", "a ]0;b")]


# --- The settings of Claude Code ---


def test_on_then_off_leaves_the_settings_as_they_were(path, tmp_path, capsys):
    file = tmp_path / "claude" / "settings.json"
    file.parent.mkdir()
    other = {"matcher": "Bash", "hooks": [{"type": "command", "command": "mine é"}]}
    before = {"model": "opus", "hooks": {"PostToolUse": [other], "Stop": []}}
    file.write_text(json.dumps(before), encoding="utf-8")
    assert main(["agent-log"]) == 0 and "off" in capsys.readouterr().out
    assert main(["agent-log", "on"]) == 0
    held = json.loads(file.read_text(encoding="utf-8"))
    assert held["hooks"]["PostToolUse"][0] == other
    assert held["hooks"]["PostToolUseFailure"] == [{"matcher": "Bash|PowerShell", "hooks": [agent_log.HOOK]}]
    assert json.loads((file.parent / "settings.json.hub.bak").read_text(encoding="utf-8")) == before
    once = file.read_bytes()
    main(["agent-log", "on"])
    assert "already on" in capsys.readouterr().out and file.read_bytes() == once
    main(["agent-log", "off"])
    assert json.loads(file.read_text(encoding="utf-8")) == before
    main(["agent-log", "off"])
    assert "already off" in capsys.readouterr().out


def test_without_settings(path, tmp_path):
    assert not agent_log.is_on() and agent_log.turn_on() and agent_log.is_on() and agent_log.turn_off()
    assert json.loads((tmp_path / "claude" / "settings.json").read_text(encoding="utf-8")) == {}


@pytest.mark.parametrize("text", ["{ // mine\n}", "[]", '{"hooks": []}', '{"hooks": {"PostToolUse": [1]}}'])
def test_settings_that_are_not_understood_are_left_alone(path, tmp_path, text):
    file = tmp_path / "claude" / "settings.json"
    file.parent.mkdir()
    file.write_text(text, encoding="utf-8")
    with pytest.raises(StoreError, match="nothing was changed"):
        agent_log.turn_on()
    assert file.read_text(encoding="utf-8") == text


@pytest.mark.skipif(sys.platform != "win32", reason="sessions are for Windows")
def test_the_session_the_agent_runs_in(kept, path, monkeypatch):
    from shell_hub.sessions import system
    from shell_hub.sessions.places import State, write_state

    path.parent.mkdir(parents=True)
    holder = system.ancestors()[0][0]
    write_state("build", State(id="abc", shell="pwsh", command=["pwsh"], folder="C:\\", venv="", started=1.0,
                               address="", key="", holder=holder))
    done, _ = kept(ended("x"))
    assert (done.session, done.session_id) == ("build", "abc")
