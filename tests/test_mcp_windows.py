"""An agent in a real session of Windows, through `hub mcp`, with the official MCP client."""

import asyncio
import contextlib
import json
import os
import subprocess
import sys
from contextlib import closing

import pytest

if sys.platform != "win32":
    pytest.skip("needs a Windows pseudoconsole", allow_module_level=True)
pytest.importorskip("mcp")

from mcp import Client, StdioServerParameters
from mcp.client.stdio import stdio_client

# `sessions` is the fixture that gives each test its own folder and closes what it opened.
from test_sessions_windows import POWERSHELL, hub, sessions, state, status, wait_until, window  # noqa: F401

from shell_hub.sessions.channel import INPUT
from shell_hub.sessions.outputs import Outputs, outputs_file
from shell_hub.sessions.start import reach

SERVER = [sys.executable, "-m", "shell_hub.cli", "mcp"]


@contextlib.asynccontextmanager
async def agent():
    server = StdioServerParameters(command=SERVER[0], args=SERVER[1:], env=dict(os.environ))
    async with Client(stdio_client(server)) as client:
        async def ask(tool, **given):
            said = await client.call_tool(tool, given)
            text = said.content[0].text
            print(f"--- {tool} {given}\n{text}")
            return said.is_error, text

        yield ask


@pytest.mark.parametrize("shell, three", [(POWERSHELL, "cmd /c 'echo three& exit 3'"), ("bash", "echo three; (exit 3)")])
def test_an_agent_opens_runs_and_reads(sessions, tmp_path, shell, three):  # noqa: F811
    async def scene():
        async with agent() as ask:
            error, said = await ask("open_session", session="work", shell=shell, folder=str(tmp_path))
            assert not error and "at its prompt" in said and "no window" not in said
            assert status() == "open"
            assert state(sessions)["agent"] and os.path.samefile(state(sessions)["folder"], tmp_path)
            assert await ask("run_command", session="work", command=three) == (False, "exit code 3\n\nthree")

            # The user began a line: the command of the agent is not added to it.
            with reach("work") as connection:
                connection.send_bytes(INPUT + b"echo half")
            assert await ask("run_command", session="work", command="echo whole") == (False, "exit code 0\n\nwhole")
            with closing(Outputs(outputs_file())) as outputs:
                wait_until(lambda: len(outputs.find("echo", agents=True)) == 2)
                assert outputs.find("echo", agents=False) == []
            _, said = await ask("read_session", session="work")
            lines = said.splitlines()
            assert "echo whole" in said and "whole" in lines and "three" in lines
            _, said = await ask("list_sessions")
            assert [each["name"] for each in json.loads(said)] == ["work"]
            assert await ask("close_session", session="work") == (False, "work is closed")
            assert status() is None

    asyncio.run(scene())


def test_a_program_that_asks_and_one_that_is_stopped():
    async def scene():
        async with agent() as ask:
            await ask("open_session", session="work", shell=POWERSHELL)
            _, said = await ask("run_command", session="work", command="$name = Read-Host 'Who'; \"it is $name\"",
                                wait_seconds=3)
            assert said.startswith("still running") and "Who:" in said
            error, said = await ask("run_command", session="work", command="'no'")
            assert error and "busy" in said
            await ask("send_keys", session="work", text="me", key="enter")
            _, said = await ask("read_session", session="work", wait_seconds=30)
            assert "it is me" in said and said.startswith("at its prompt")

            await ask("run_command", session="work", command="Start-Sleep 300", wait_seconds=2)
            await ask("send_keys", session="work", key="ctrl-c")
            _, said = await ask("read_session", session="work", wait_seconds=30)
            assert said.startswith("at its prompt")

    asyncio.run(scene())


def test_the_output_of_a_command_that_shows_secrets_stays_in_the_window(tmp_path):
    (tmp_path / ".env").write_text("just some words\n")

    async def scene():
        async with agent() as ask:
            await ask("open_session", session="work", shell=POWERSHELL, folder=str(tmp_path))
            _, said = await ask("run_command", session="work", command="Get-Content .env")
            assert "left out" in said and "just some words" not in said
            _, said = await ask("read_session", session="work")
            assert "Get-Content .env" in said and "just some words" not in said

    asyncio.run(scene())


def test_a_long_output():
    async def scene():
        async with agent() as ask:
            await ask("open_session", session="work", shell=POWERSHELL)
            error, said = await ask("run_command", session="work", command="1..9000 | % { \"row $_ \" + 'z' * 85 }",
                                    wait_seconds=200)
            assert not error and said.startswith("exit code 0")
            assert "row 9000 z" in said[-200:] and len(said) < 45_000

    asyncio.run(scene())


def test_the_sessions_of_the_user_are_only_read():
    first = window()
    first.wait_for("PS ")
    first.type("'one ' + 'two'\r")
    first.wait_for("one two")

    async def scene():
        async with agent() as ask:
            error, said = await ask("read_session", session="work")
            assert not error and "one two" in said
            for tool, given in (("run_command", {"command": "'x'"}), ("send_keys", {"key": "enter"}),
                                ("close_session", {}), ("open_session", {})):
                error, said = await ask(tool, session="work", **given)
                assert error and "a session of the user" in said

    asyncio.run(scene())
    assert status() == "open"  # reading took nothing from its window
    first.close()


def test_nothing_is_typed_out_of_sight():
    async def scene():
        async with agent() as ask:
            await ask("open_session", session="work", shell=POWERSHELL)
            await ask("run_command", session="work", command="$kept = 42")
            assert hub("detach", "work").returncode == 0
            wait_until(lambda: status() == "waiting")
            error, said = await ask("run_command", session="work", command="'x'")
            assert error and "no window" in said
            error, _ = await ask("open_session", session="work")
            assert not error and status() == "open"
            assert await ask("run_command", session="work", command="$kept") == (False, "exit code 0\n\n42")

    asyncio.run(scene())


def test_the_session_outlives_an_agent_that_is_killed():
    """Claude Code ends a server with the processes it started, and those they started."""
    server = subprocess.Popen(SERVER, stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8")
    call = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "open_session", "arguments": {"session": "work", "shell": POWERSHELL}}}
    server.stdin.write(json.dumps(call) + "\n")
    server.stdin.flush()
    assert not json.loads(server.stdout.readline())["result"]["isError"]
    subprocess.run(["taskkill", "/T", "/F", "/PID", str(server.pid)], check=True)
    server.wait()
    assert status() == "open"
