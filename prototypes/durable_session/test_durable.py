"""Gate G2, on a real Windows: a PowerShell session stays alive, its window closed then reopened."""

import ctypes
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from multiprocessing import AuthenticationError
from multiprocessing.connection import Client
from pathlib import Path

import pytest

if sys.platform != "win32":
    pytest.skip("needs a Windows pseudoconsole", allow_module_level=True)

from conpty import kernel32
from terminal import Terminal

HERE = Path(__file__).parent
DURABLE = [sys.executable, str(HERE / "durable.py")]
# The commands typed here must not reach the history of the person who runs the tests.
QUIET = ["-NoLogo", "-NoProfile", "-NoExit", "-Command", "Set-PSReadLineOption -HistorySaveStyle SaveNothing"]
# PowerShell 7, or the 5.1 of Windows where there is none, or the one asked for.
POWERSHELL = [os.environ.get("TEST_SHELL") or shutil.which("pwsh") or "powershell", *QUIET]
GIT_BASH = [r"C:\Program Files\Git\bin\bash.exe", "--norc", "--noprofile", "-i"]


@pytest.fixture(autouse=True)
def sessions(tmp_path, monkeypatch):
    monkeypatch.setenv("HUB_SESSIONS", str(tmp_path))
    monkeypatch.setenv("HISTFILE", "/dev/null")  # for Git Bash
    yield tmp_path
    for state in tmp_path.glob("*.json"):
        subprocess.run([*DURABLE, "close", state.stem], timeout=30)
    for log in tmp_path.glob("*.log"):
        print(log.name, log.read_text(encoding="utf-8"))


def window(name="work", shell=POWERSHELL, **size):
    return Terminal([*DURABLE, "open", name, *shell], **size)


def listed():
    return subprocess.run([*DURABLE, "list"], capture_output=True, text=True, timeout=30).stdout


def wait_until(true, seconds=20):
    deadline = time.monotonic() + seconds
    while not true():
        assert time.monotonic() < deadline, "it never happened"
        time.sleep(0.05)


def state(sessions, name="work"):
    return json.loads((sessions / f"{name}.json").read_text())


def test_powershell_outlives_its_window():
    first = window()
    first.wait_for("PS ")
    first.type("$kept = 40 + 2; cd C:\\Windows; \"pid=$PID\"\r")
    first.wait_for("PS C:\\Windows>")
    pid = next(line for line in first.lines() if line.startswith("pid="))
    first.close()
    wait_until(lambda: "work\twaiting" in listed())

    second = window()
    second.wait_for(pid)  # what was on the screen is back
    second.type("\"again kept=$kept pid=$PID\"\r")
    second.wait_for(f"again kept=42 {pid}")
    assert "work\topen" in listed()
    second.close()


def test_git_bash_outlives_its_window():
    first = window(shell=GIT_BASH)
    first.wait_for("$")
    first.type("kept=$((40+2)); echo pid=$$.\r")
    first.wait_for("pid=")
    first.settle()
    pid = next(line for line in first.lines() if line.startswith("pid=") and line.endswith("."))
    first.close()
    second = window(shell=GIT_BASH)
    second.wait_for(pid)
    second.type("echo again kept=$kept pid=$$.\r")
    second.wait_for(f"again kept=42 {pid}")
    second.close()


def test_a_command_goes_on_while_the_window_is_closed(tmp_path):
    first = window()
    first.wait_for("PS ")
    # One file per tick: a file that PowerShell writes cannot always be read at the same time.
    first.type(f"1..60 | % {{ \"tick $_\"; Set-Content \"{tmp_path}\\tick$_\" ''; Start-Sleep -m 200 }}; 'all done'\r")
    first.wait_for("tick 3")
    first.close()
    before = len(list(tmp_path.glob("tick*")))
    wait_until(lambda: len(list(tmp_path.glob("tick*"))) > before + 10)
    second = window()
    second.wait_for("tick 60")
    second.wait_for("all done")
    second.close()


def test_the_close_button_of_a_real_window():
    """A classic console window, closed with the message its X button sends."""
    first = window()
    first.wait_for("PS ")
    first.type("$kept = 'from the first window'\r")
    first.settle()
    first.close()

    before = console_windows()
    real = subprocess.Popen(
        ["conhost.exe", *DURABLE, "open", "work"], creationflags=subprocess.CREATE_NEW_CONSOLE)
    wait_until(lambda: "work\topen" in listed())
    wait_until(lambda: console_windows() - before)
    for handle in console_windows() - before:
        ctypes.windll.user32.PostMessageW(wintypes.HWND(handle), 0x0010, 0, 0)  # WM_CLOSE
    real.wait(20)
    wait_until(lambda: "work\twaiting" in listed())

    again = window()
    again.type("\"kept: $kept\"\r")
    again.wait_for("kept: from the first window")
    again.close()


def console_windows():
    found = set()
    user32 = ctypes.windll.user32

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(handle, _):
        name = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(wintypes.HWND(handle), name, 64)
        if name.value == "ConsoleWindowClass" and user32.IsWindowVisible(wintypes.HWND(handle)):
            found.add(handle)
        return True

    user32.EnumWindows(each, 0)
    return found


def test_a_window_that_kills_all_it_started(sessions):
    """Some hosts keep their programs in a job that ends with them, and lets none out."""
    host = subprocess.Popen(
        [sys.executable, str(HERE / "jailed_window.py"), *DURABLE, "open", "work", *POWERSHELL],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    assert "PS " in host.stdout.readline()
    host.kill()
    host.wait()
    second = window()
    second.type("\"alive: $($PID -eq " + str(state(sessions)["shell"]) + ")\"\r")
    second.wait_for("alive: True")
    second.type("\"dir: $env:HUB_SESSIONS\"\r")  # the environment came along
    second.wait_for(f"dir: {sessions}"[:60])
    second.close()


def test_ctrl_c_stops_the_command_and_not_the_session():
    first = window()
    first.wait_for("PS ")
    first.type("Start-Sleep 100; 'not stopped'\r")
    first.settle()
    first.close()
    second = window()
    second.wait_for("Start-Sleep")
    second.settle()
    second.type("\x03")
    wait_until(lambda: second.text().count("PS ") == 2)  # a console drops what is typed before that
    second.type("'still ' + 'here'\r")
    second.wait_for("still here", 10)
    second.close()


@pytest.mark.parametrize("f12", ["\x1b[24~", "\x1b[123;88;0;1;0;1_\x1b[123;88;0;0;0;1_"], ids=["plain", "full"])
def test_f12_leaves_and_exit_ends(sessions, f12):
    first = window()
    first.wait_for("PS ")
    first.type(f12)
    first.wait_for("work goes on")
    assert first.console.wait() == 0
    assert "work\twaiting" in listed()
    second = window()
    second.wait_for("PS ")
    second.type("exit 7\r")
    second.wait_for("work ended, exit code 7")
    assert second.console.wait() == 7
    assert listed() == ""


def test_reopened_in_a_window_of_another_size():
    first = window(cols=100, rows=30)
    first.wait_for("PS ")
    first.type("1..50 | % { \"line $_ \" + 'x' * 70 }\r")
    first.wait_for("line 50")
    first.settle()
    first.close()
    second = window(cols=70, rows=20)
    second.wait_for("line 50")
    second.settle()
    print(second.text())
    second.type("'one ' + 'two'\r")
    second.settle()
    print("-" * 70, second.text(), sep="\n")
    last = [line for line in second.lines() if line]
    assert last[-1].startswith("PS ") and last[-1].endswith(">")
    assert last[-2] == "one two"
    assert last[-3].endswith("'one ' + 'two'")
    second.close()


def test_a_prompt_wider_than_the_new_window(tmp_path):
    """The line being typed may be drawn wrong, as after any narrowing. What it does, and the next one, are right."""
    folder = tmp_path / ("long" * 20)
    folder.mkdir()
    first = window(cols=200)
    first.wait_for("PS ")
    first.type(f"cd '{folder}'\r")
    first.settle()
    first.close()
    second = window(cols=70)
    second.settle()
    second.type("'one ' + 'two'\r")
    second.wait_for("one two")
    second.settle()
    print(second.text())
    second.type("cd C:\\; 'three ' + 'four'\r")
    second.wait_for("three four")
    second.settle()
    print("-" * 70, second.text(), sep="\n")
    assert [line for line in second.lines() if line][-2:] == ["three four", "PS C:\\>"]
    second.close()


def test_a_full_screen_program_comes_back():
    vim = [r"C:\Program Files\Git\usr\bin\vim.exe", "-u", "NONE", "-i", "NONE", "-N", str(HERE / "conpty.py")]
    first = window(shell=vim)
    first.wait_for("A program in a Windows pseudoconsole")
    first.settle()
    seen = first.text()
    first.close()
    second = window(shell=vim)
    second.wait_for("A program in a Windows pseudoconsole")
    second.settle()
    assert second.text() == seen
    second.type(":q!\r")
    second.wait_for("ended, exit code 0")
    second.close()


def test_accents_and_emoji_both_ways():
    # The line editor of PowerShell 5.1 loses some of the € and emoji typed, without a session too: measure.py counts
    # them. There, they are only printed.
    typed = "été 日本" if "powershell" in POWERSHELL[0].lower() else "été 日本 € 🎉"
    # Wide enough for the line: a console and pyte do not give an emoji the same width, so they wrap differently.
    first = window(cols=140)
    first.wait_for("PS ")
    first.type(f"'{typed}' + ' ' + [char]0x20AC + [char]::ConvertFromUtf32(0x1F389) + '.'\r")
    first.wait_for("€🎉.")
    first.settle()
    seen = first.text()
    assert f"'{typed}'" in seen
    first.close()
    second = window(cols=140)
    second.wait_for("€🎉.")
    second.settle()
    assert second.text() == seen
    second.close()


def test_a_second_window_takes_the_session_even_from_a_frozen_one():
    first = window()
    first.wait_for("PS ")
    handle = kernel32.OpenProcess(0x0800, False, first.console.pid)
    ctypes.windll.ntdll.NtSuspendProcess(wintypes.HANDLE(handle))
    second = window()
    second.type("1..5000 | % { \"fill $_\" }; 'free ' + 'again'\r")
    second.wait_for("free again", 60)
    ctypes.windll.ntdll.NtResumeProcess(wintypes.HANDLE(handle))
    first.wait_for("was opened in another window")
    first.close()
    second.close()


def test_a_long_output_is_cut_at_a_line():
    first = window()
    first.wait_for("PS ")
    first.type("1..8000 | % { \"row $_ \" + 'z' * 85 }; 'the ' + 'end'\r")
    first.wait_for("the end", 60)
    first.settle()
    seen = first.text()
    first.close()
    second = window()
    second.wait_for("the end")
    second.settle()
    assert second.text() == seen
    assert b"row 6500 " in second.raw  # there is scrollback, not only the screen
    second.close()


def test_who_may_connect(sessions):
    first = window()
    first.wait_for("PS ")
    silent = threading.Thread(target=lambda: Client(state(sessions)["address"], "AF_PIPE"), daemon=True)
    silent.start()
    with pytest.raises((AuthenticationError, EOFError, OSError)):
        Client(state(sessions)["address"], "AF_PIPE", authkey=b"wrong")
    first.type("'not ' + 'disturbed'\r")
    first.wait_for("not disturbed")
    acl = subprocess.run(["icacls", os.environ["LOCALAPPDATA"]], capture_output=True, text=True).stdout
    print(acl)
    first.close()


def test_two_sessions_and_a_dead_one(sessions):
    one, two = window("one"), window("two")
    one.wait_for("PS ")
    two.wait_for("PS ")
    assert "one\topen" in listed() and "two\topen" in listed()
    subprocess.run(["taskkill", "/F", "/PID", str(state(sessions, "one")["holder"])], check=True)
    one.wait_for("one was lost")
    assert listed().split("\t")[0] == "two"  # one holder per session: the other is untouched
    one.close()
    two.close()


def test_wsl_if_there_is_one():
    if not shutil.which("wsl") or subprocess.run(["wsl", "-e", "true"], capture_output=True).returncode:
        pytest.skip("no WSL here")
    first = window(shell=["wsl", "-e", "env", "HISTFILE=/dev/null", "bash", "--norc", "--noprofile", "-i"])
    first.type("kept=$((40+2)); echo ready\r")
    first.settle(3)
    first.close()
    second = window()
    second.type("echo again $kept\r")
    second.wait_for("again 42")
    second.close()
