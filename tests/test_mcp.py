"""The MCP server, the part that needs no Windows. The rest is in test_mcp_windows.py."""

import base64
import io
import json
import sys
import threading

import pytest

from shell_hub.cli import main
from shell_hub.errors import StoreError
from shell_hub.mcp import CALLS, KEYS, TOOLS, Server, cut
from shell_hub.sessions import places
from shell_hub.sessions.private import HIDDEN
from shell_hub.sessions.replay import Replay
from shell_hub.sessions.view import View

# --- What a session shows ---

MARK = "m4rk"


def osc(text):
    return f"\x1b]{text}\x07".encode()


def prompt(text="PS C:\\> "):
    return osc(f"7733;{MARK};QzpcXA==;") + text.encode()


def typed(text, mark=MARK):
    said = base64.b64encode(text.encode()).decode()
    return text.encode() + b"\r\n" + osc(f"7734;{mark};b;{said}") + osc(f"133;C;aid={mark}")


def ended(code, mark=MARK):
    return osc(f"133;D;{code};aid={mark}")


def seen(*drawn, cols=80, rows=10):
    view = View(cols, rows, MARK)
    for data in drawn:
        view.feed(data)
    return view


def test_a_command_and_its_output():
    view = seen(prompt())
    assert view.ready and not view.running
    view.feed(typed("dir") + b"one\r\n")
    assert view.running and not view.ready and view.output(view.running) == ["one"]
    view.feed(b"two\r\n" + ended(3) + prompt())
    done = view.commands[0]
    assert (done.typed, done.ended, done.code, done.lines) == ("dir", True, 3, ["one", "two"])
    assert view.ready
    assert view.text() == ["PS C:\\> dir", "one", "two", "PS C:\\>"]


def test_it_reads_the_same_wherever_the_bytes_are_cut():
    drawn = prompt() + typed("dir é") + "là\r\nend".encode() + ended(0) + prompt()
    whole = seen(drawn)
    for cut_at in range(len(drawn)):
        view = seen(drawn[:cut_at], drawn[cut_at:])
        assert view.text() == whole.text() and view.commands == whole.commands, cut_at


def test_a_question_is_read_before_its_line_ends():
    view = seen(prompt(), typed("npm init"), b"Continue? [y/N] ")
    assert view.output(view.running) == ["Continue? [y/N]"]


def test_a_menu_is_read_under_the_cursor_too():
    view = seen(prompt(), typed("menu"), b"Pick:\r\n> a\r\n  b\r\n\x1b[2A")
    assert view.output(view.running) == ["Pick:", "> a", "  b"]


def test_a_full_screen_program_is_read_as_it_is():
    view = seen(prompt(), typed("vim x"), b"\x1b[?1049h\x1b[Hfirst\x1b[4;1H~\x1b[1;1H")
    assert view.output(view.running) == ["first", "", "", "~"]
    view.feed(b"\x1b[?1049l" + ended(0) + prompt())
    assert view.text() == ["PS C:\\> vim x", "PS C:\\>"]


def test_the_output_of_a_secret_command_never_comes_out():
    # Without a line break at its end, the prompt is drawn behind it; the console may also draw it again later.
    for end in (b"", b"\r\n"):
        view = seen(prompt(), typed("op read op://vault/item"), b"plain-words-here" + end)
        assert view.output(view.running) == [HIDDEN]
        view.feed(ended(0) + prompt() + typed("dir") + b"plain-words-here\r\nfile\r\n" + ended(0) + prompt())
        assert "plain-words" not in "\n".join(view.text())
        assert view.commands[0].lines == [HIDDEN]
        assert view.commands[1].lines == [HIDDEN, "file"]


def test_a_secret_command_left_out_of_the_history_of_bash():
    drawn = b"$  cat .env\r\n" + osc(f"7734;{MARK};n;1;ls") + osc(f"133;C;aid={MARK}") + b"word\r\n" + ended(0)
    assert seen(ended(0), drawn).commands[0].lines == [HIDDEN]


def test_a_line_that_looks_secret_is_left_out():
    view = seen(prompt(), typed("env"), b"API_KEY=abcdef0123456789\r\nHOME=/x\r\n", ended(0))
    assert view.commands[0].lines == [HIDDEN, "HOME=/x"]


def test_a_file_shown_cannot_end_a_command():
    view = seen(prompt(), typed("cat .env"), ended(0, "guess") + b"word\r\n")
    assert view.running and view.output(view.running) == [HIDDEN]


def test_a_flood_that_hid_the_start_of_a_command():
    view = seen(prompt())
    view.feed(b"line 9998\r\nline 9999\r\n" + ended(0) + prompt(), gap=True)
    assert len(view.commands) == 1 and view.commands[0].code == 0 and view.commands[0].lines[-1] == "line 9999"
    view.feed(ended(0) + prompt("$ "))  # bash says it at each prompt
    assert len(view.commands) == 1


def test_what_was_drawn_since_a_point():
    replay = Replay(limit=100)
    replay.add(b"\x1b[?1049habc")
    assert replay.since(0) == (0, b"\x1b[?1049habc")
    assert replay.since(8) == (8, b"abc")
    assert replay.since(replay.total) == (11, b"")
    for _ in range(30):
        replay.add(b"0123456\r\n")
    start, data = replay.since(0)
    assert start > 0 and data.startswith(b"\x1b[?1049h")
    assert replay.since(start) == (start, data.removeprefix(b"\x1b[?1049h"))


def test_a_session_of_an_older_hub_is_still_read(tmp_path, monkeypatch):
    monkeypatch.setenv("HUB_SESSIONS", str(tmp_path))
    held = {"id": "1", "shell": "pwsh", "command": ["pwsh"], "folder": "/x", "venv": "", "started": 1.5, "address": "",
            "key": "00", "holder": 3}
    (tmp_path / "old.json").write_text(json.dumps(held))
    assert places.read_state("old").agent == ""


# --- The protocol ---


def answers(*messages, calls=None):
    """What the server says to these messages, by the id of the request."""
    out = io.StringIO()
    before = set(threading.enumerate())
    Server(out, {**CALLS, **(calls or {})}).serve(io.StringIO("".join(
        (m if isinstance(m, str) else json.dumps({"jsonrpc": "2.0", **m})) + "\n" for m in messages)))
    for thread in set(threading.enumerate()) - before:
        thread.join(10)
    return {said.get("id"): said for said in map(json.loads, out.getvalue().splitlines())}


def call(name, arguments=None, request=1):
    return {"id": request, "method": "tools/call", "params": {"name": name, "arguments": arguments or {}}}


def test_hello():
    said = answers({"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
                   {"id": 2, "method": "initialize", "params": {"protocolVersion": "2099-01-01"}},
                   {"method": "notifications/initialized"},
                   {"id": 3, "method": "ping"})
    assert said[1]["result"]["protocolVersion"] == "2025-06-18"
    assert said[2]["result"]["protocolVersion"] == "2025-11-25"
    assert said[3]["result"] == {} and len(said) == 3


def test_what_is_not_understood_is_said():
    said = answers("{", "[]", {"id": 1, "method": "server/discover"}, call("format_disk", request=2))
    assert said[None]["error"]["code"] == -32600
    assert said[1]["error"]["code"] == -32601
    assert said[2]["error"]["code"] == -32602


def test_every_tool_has_its_call_and_its_schema():
    tools = answers({"id": 1, "method": "tools/list"})[1]["result"]["tools"]
    assert [tool["name"] for tool in tools] == list(CALLS) == [tool["name"] for tool in TOOLS]
    for tool in tools:
        assert set(tool["inputSchema"]["required"]) <= set(tool["inputSchema"]["properties"])


@pytest.mark.parametrize("name, given, why", [
    ("run_command", {"session": "a"}, "command is missing"),
    ("run_command", {"session": "a", "command": 3}, "takes a text"),
    ("open_session", {"shell": "cmd"}, "takes one of"),
    ("close_session", {"session": "a", "force": True}, "force is unknown"),
])
def test_arguments_that_are_refused(name, given, why):
    result = answers(call(name, given))[1]["result"]
    assert result["isError"] and why in result["content"][0]["text"]


def test_the_agent_is_named_and_its_errors_are_told():
    def who(given, by, cancelled):
        return by

    def fails(given, by, cancelled):
        raise StoreError("no window")

    hello = {"id": 0, "method": "initialize", "params": {"clientInfo": {"name": "claude-code", "version": "1"}}}
    said = answers(hello, call("list_sessions"), call("close_session", {"session": "a"}, 2),
                   calls={"list_sessions": who, "close_session": fails})
    assert said[1]["result"] == {"content": [{"type": "text", "text": "claude-code"}], "isError": False}
    assert said[2]["result"] == {"content": [{"type": "text", "text": "no window"}], "isError": True}


def test_a_cancelled_call_ends_and_says_nothing():
    freed = threading.Event()

    def waits(given, by, cancelled):
        if cancelled.wait(10):
            freed.set()
        return "late"

    said = answers(call("list_sessions"), {"method": "notifications/cancelled", "params": {"requestId": 1}},
                   {"id": 2, "method": "ping"}, calls={"list_sessions": waits})
    assert freed.is_set() and list(said) == [2]


def test_a_long_answer_keeps_its_two_ends():
    text = cut([f"line {number}" for number in range(10_000)], 1000)
    assert text.startswith("line 0\n") and text.endswith("line 9999") and len(text) < 1100
    assert cut(["a", HIDDEN]) == "a\n[left out: it may hold a secret]"


def test_the_keys_are_single_ones():
    assert KEYS["ctrl-c"] == "\x03" and all(KEYS.values())


@pytest.mark.skipif(sys.platform == "win32", reason="there it works")
def test_elsewhere_it_says_so(capsys):
    assert main(["mcp"]) == 2
    assert "tmux" in capsys.readouterr().err
