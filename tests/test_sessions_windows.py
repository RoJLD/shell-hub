"""Sessions on a real Windows: a shell stays alive, its window closed then reopened."""

import contextlib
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
if not os.environ.get("CI") and not os.environ.get("HUB_TEST_SESSIONS"):
    pytest.skip("types in the PowerShell history of this user, and closes a console window opened meanwhile: "
                "set HUB_TEST_SESSIONS=1 to accept it", allow_module_level=True)

from session_terminal import Terminal

from shell_hub.sessions.conpty import kernel32
from shell_hub.sessions.places import patiently

HERE = Path(__file__).parent
HUB = [sys.executable, "-m", "shell_hub.cli", "sessions"]
# PowerShell 7, or the 5.1 of Windows where there is none, or the one asked for.
POWERSHELL = os.environ.get("TEST_SHELL") or ("pwsh" if shutil.which("pwsh") else "powershell")


@pytest.fixture(autouse=True)
def sessions(tmp_path, monkeypatch):
    monkeypatch.setenv("HUB_SESSIONS", str(tmp_path))
    monkeypatch.setenv("HISTFILE", "/dev/null")
    monkeypatch.setenv("WSLENV", "HISTFILE/u")
    yield tmp_path
    for state in tmp_path.glob("*.json"):
        subprocess.run([*HUB, "close", state.stem], timeout=30)
    for log in tmp_path.glob("*.log"):
        print(log.name, log.read_text(encoding="utf-8"))


def window(name="work", shell=POWERSHELL, program=(), **size):
    """Open a session, or find it again when neither a shell nor a program is given."""
    what = ["--", *program] if program else ["--shell", shell] if shell else []
    return Terminal([*HUB, "open", name, *what], **size)


def again(name="work", **size):
    return window(name, shell=None, **size)


def hub(*words):
    return subprocess.run([*HUB, *words], capture_output=True, text=True, encoding="utf-8", timeout=60)


def listed():
    return hub("list").stdout


def wait_until(true, seconds=60):
    deadline = time.monotonic() + seconds
    while not true():
        assert time.monotonic() < deadline, "it never happened"
        time.sleep(0.05)


def status(name="work"):
    """open, waiting, stopped, or nothing."""
    done = hub("list")
    assert done.returncode == 0 and not done.stderr, done.stderr
    lines = [line.split() for line in done.stdout.splitlines()]
    return next((words[1] for words in lines if words[0] == name), None)


def state(sessions, name="work"):
    file = sessions / f"{name}.json"
    wait_until(file.exists)
    return json.loads(patiently(file.read_text))


def test_the_sessions_for_another_program(sessions):
    first = window(shell="powershell")
    first.wait_for("PS ")
    (sessions / "torn.json").write_text("{", encoding="utf-8")
    done = hub("--json")
    assert done.returncode == 0 and not done.stderr, done.stderr
    torn, work = json.loads(done.stdout)
    assert torn["name"] == "torn" and torn["state"] == "error" and "torn.json" in torn["problem"]
    held = state(sessions)
    assert work == {"name": "work", "state": "open", "problem": "", "shell": "powershell", "folder": held["folder"],
                    "host": "", "started": held["started"], "agent": "", "lot": None}
    assert held["key"] not in done.stdout and held["address"] not in done.stdout
    first.close()
    wait_until(lambda: json.loads(hub("list", "--json").stdout)[1]["state"] == "waiting")
    (sessions / "torn.json").unlink()


def test_powershell_outlives_its_window():
    first = window()
    first.wait_for("PS ")
    first.type("$kept = 40 + 2; cd C:\\Windows; \"pid=$PID\"\r")
    first.wait_for("PS C:\\Windows>")
    pid = next(line for line in first.lines() if line.startswith("pid="))
    first.close()
    wait_until(lambda: status() == "waiting")

    second = again()
    second.wait_for(pid)  # what was on the screen is back
    second.type("\"again kept=$kept pid=$PID\"\r")
    second.wait_for(f"again kept=42 {pid}")
    assert status() == "open"
    second.close()


def test_git_bash_outlives_its_window():
    first = window(shell="bash")
    first.wait_for("$")
    first.type("kept=$((40+2)); echo pid=$$.\r")
    first.wait_for("pid=")
    first.settle()
    pid = next(line for line in first.lines() if line.startswith("pid=") and line.endswith("."))
    first.close()
    second = again()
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
    second = again()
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
        ["conhost.exe", *HUB, "open", "work"], creationflags=subprocess.CREATE_NEW_CONSOLE)
    wait_until(lambda: status() == "open")
    wait_until(lambda: console_windows() - before)
    for handle in console_windows() - before:
        ctypes.windll.user32.PostMessageW(wintypes.HWND(handle), 0x0010, 0, 0)  # WM_CLOSE
    real.wait(20)
    wait_until(lambda: status() == "waiting")

    third = again()
    third.type("\"kept: $kept\"\r")
    third.wait_for("kept: from the first window")
    third.close()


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
        [sys.executable, str(HERE / "session_jail.py"), *HUB, "open", "work", "--shell", POWERSHELL],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    assert "PS " in host.stdout.readline()
    wait_until(lambda: status() == "open")
    host.kill()
    host.wait()
    second = again()
    second.type("'still ' + 'alive'\r")
    second.wait_for("still alive")
    second.type("\"dir: $env:HUB_SESSIONS\"\r")  # the environment came along
    second.wait_for(f"dir: {sessions}"[:60])
    second.close()


def test_ctrl_c_stops_the_command_and_not_the_session():
    first = window()
    first.wait_for("PS ")
    first.type("Start-Sleep 100; 'not stopped'\r")
    first.settle()
    first.close()
    second = again()
    second.wait_for("Start-Sleep")
    second.settle()
    second.type("\x03")
    wait_until(lambda: second.text().count("PS ") >= 2)  # a console drops what is typed before that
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
    assert status() == "waiting"
    second = again()
    second.wait_for("PS ")
    second.type("exit 7\r")
    second.wait_for("work ended, exit code 7")
    assert second.console.wait() == 7
    assert status() is None


@pytest.mark.parametrize("size", [(70, 20), (140, 45)], ids=["smaller", "larger"])
def test_reopened_in_a_window_of_another_size(size):
    first = window(cols=100, rows=30)
    first.wait_for("PS ")
    first.type("cd C:\\; 1..50 | % { \"line $_ \" + 'x' * 70 }\r")
    first.wait_for("line 50")
    first.settle()
    first.close()
    second = again(cols=size[0], rows=size[1])
    second.wait_for("line 50")
    second.settle()
    print(second.text())
    assert second.text().count("line 50") == 1  # drawn again, and once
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
    second = again(cols=70)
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


def test_a_full_screen_program_comes_back(tmp_path):
    text = tmp_path / "text.txt"
    text.write_text("A text to edit\n" + "".join(f"line {number} of it\n" for number in range(100)))
    vim = [r"C:\Program Files\Git\usr\bin\vim.exe", "-u", "NONE", "-i", "NONE", "-N", str(text)]
    first = window(program=vim)
    first.wait_for("A text to edit")
    first.settle()
    seen = first.text()
    first.close()
    second = again()
    second.wait_for("A text to edit")
    second.settle()
    assert second.text() == seen
    second.type(":q!\r")
    second.wait_for("ended, exit code 0")
    second.close()


def test_accents_and_emoji_both_ways():
    # The line editor of PowerShell 5.1 loses some of the € and emoji typed, without a session too: measure.py counts
    # them. There, they are only printed.
    typed = "été 日本" if POWERSHELL == "powershell" else "été 日本 € 🎉"
    # Wide enough for the line: a console and pyte do not give an emoji the same width, so they wrap differently.
    first = window(cols=140)
    first.wait_for("PS ")
    first.type(f"'{typed}' + ' ' + [char]0x20AC + [char]::ConvertFromUtf32(0x1F389) + '.'\r")
    first.wait_for("€🎉.")
    first.settle()
    seen = first.text()
    assert f"'{typed}'" in seen
    first.close()
    second = again(cols=140)
    second.wait_for("€🎉.")
    second.settle()
    assert second.text() == seen
    second.close()


def test_a_second_window_takes_the_session_even_from_a_frozen_one():
    first = window()
    first.wait_for("PS ")
    handle = kernel32.OpenProcess(0x0800, False, first.console.pid)
    ctypes.windll.ntdll.NtSuspendProcess(wintypes.HANDLE(handle))
    second = again()
    second.type("1..5000 | % { \"fill $_\" }; 'free ' + 'again'\r")
    second.wait_for("free again", 180)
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
    second = again()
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
    first.close()


def test_two_sessions_and_a_dead_one(sessions):
    one, two = window("one"), window("two")
    one.wait_for("PS ")
    two.wait_for("PS ")
    assert status("one") == "open" and status("two") == "open"
    subprocess.run(["taskkill", "/F", "/PID", str(state(sessions, "one")["holder"])], check=True)
    one.wait_for("one was lost")
    assert status("one") == "stopped" and status("two") == "open"  # one holder per session: the other is untouched
    one.close()
    two.close()


def test_wsl_if_there_is_one(sessions):
    if not shutil.which("wsl") or subprocess.run(["wsl", "-e", "true"], capture_output=True).returncode:
        pytest.skip("no WSL here")
    first = window(shell="wsl", cols=140)
    first.settle(3)
    # Not in /tmp: Ubuntu may empty it when it stops, which it does soon after its last program.
    first.type("kept=$((40+2)); mkdir -p ~/'.hub test é'; cd ~/'.hub test é'\r")
    wait_until(lambda: state(sessions)["folder"].endswith("/.hub test é"))
    folder = state(sessions)["folder"]
    first.close()
    second = again(cols=140)
    second.type("echo again $kept\r")
    second.wait_for("again 42")
    die(sessions)
    second.close()
    third = again(cols=140)
    third.settle(3)
    third.type("echo in:$PWD.\r")
    third.wait_for(f"in:{folder}.")
    third.type("cd; rmdir '.hub test é'\r")
    third.settle()
    third.close()


def test_a_server_that_cannot_be_reached_stays_listed():
    nowhere = "ssh://127.0.0.1:1"
    first = Terminal([*HUB, "open", "server", "--ssh", nowhere])
    first.wait_for(f"The connection to {nowhere} failed or was cut")
    assert first.console.wait() == 255
    assert status("server") == "stopped" and nowhere in listed()
    second = again("server")  # without saying the server again
    second.wait_for(f"The connection to {nowhere} failed or was cut")
    assert hub("close", "server").returncode == 0
    assert status("server") is None


@pytest.fixture
def server():
    """The sshd of a WSL distribution, set up by .github/workflows/sessions.yml."""
    host = os.environ.get("HUB_TEST_SSH")
    if not host:
        pytest.skip("no server to test with")
    root = ["wsl", "-u", "root", "--"]
    running = subprocess.Popen(  # WSL empties /run each time it starts
        [*root, "sh", "-c", "mkdir -p /run/sshd && exec /usr/sbin/sshd -D -e -p 2222"])
    wait_until(lambda: not subprocess.run(["ssh", host, "true"], timeout=60).returncode)
    yield host, lambda *words: subprocess.run([*root, *words], check=True)
    subprocess.run([*root, "tmux", "kill-server"])
    running.kill()


def test_a_cut_connection_to_a_server_is_taken_up_again(server):
    host, on_server = server
    first = Terminal([*HUB, "open", "far", "--ssh", host])
    first.wait_for("[far]")  # the status line of tmux
    first.type("kept=$((40+2)); echo ready-$kept\r")
    first.wait_for("ready-42")

    first.close()  # the window alone: the session of this computer holds the connection
    wait_until(lambda: status("far") == "waiting")
    second = Terminal([*HUB, "open", "far", "--ssh", host])  # the same words find it again
    second.wait_for("ready-42")
    assert status("far") == "open"

    on_server("pkill", "-f", "^sshd: .*@pts")
    second.wait_for("failed or was cut")
    assert status("far") == "stopped"
    third = again("far")
    third.wait_for("ready-42")
    third.type("echo again-$kept\r")
    third.wait_for("again-42")
    third.close()

    closed = hub("close", "far")
    assert f"hub sessions list --ssh {host}" in closed.stdout
    wait_until(lambda: hub("list", "--ssh", host).stdout.split()[:2] == ["far", "waiting"])


# --- After a restart of Windows ---


def die(sessions, name="work"):
    """What a power cut does: the session and its shell are gone, and nobody could write anything.

    The session first: were its shell killed before it, it would take that for the end of the shell, as after `exit`."""
    subprocess.run(["taskkill", "/F", "/PID", str(state(sessions, name)["holder"])], check=True)
    wait_until(lambda: status(name) == "stopped")


@pytest.mark.parametrize("shell", [POWERSHELL, "bash"])
def test_a_session_starts_again_in_its_folder(sessions, tmp_path, shell):
    folder = tmp_path / "là bas [1]"
    venv = tmp_path / "my env"
    folder.mkdir()
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(venv)], check=True)
    first = window(shell=shell, cols=200)
    if shell == "bash":
        first.wait_for("$")
        first.type(f"cd '{folder.as_posix()}'; . '{venv.as_posix()}/Scripts/activate'\r")
    else:
        first.wait_for("PS ")
        first.type(f"Set-Location -LiteralPath '{folder}'; & '{venv}\\Scripts\\Activate.ps1'\r")
    wait_until(lambda: state(sessions)["folder"] and Path(state(sessions)["folder"]) == folder)
    wait_until(lambda: state(sessions)["venv"])
    first.settle()
    die(sessions)
    first.wait_for("work was lost")
    first.close()

    second = again(cols=200)
    second.wait_for("(my env)")
    second.settle()
    if shell == "bash":
        second.type("echo \"in:$(pwd -W).\"; command -v python\r")
        second.wait_for(f"in:{folder.as_posix()}.")
    else:
        second.type("\"in:$PWD.\"; (Get-Command python).Source\r")
        second.wait_for(f"in:{folder}.")
    second.settle()
    assert "my env" in second.text().split("in:")[-1]
    assert status() == "open"
    second.close()


def test_a_session_whose_folder_is_gone_starts_at_home(sessions, tmp_path):
    folder = tmp_path / "gone"
    folder.mkdir()
    first = window()
    first.wait_for("PS ")
    first.type(f"cd '{folder}'\r")
    wait_until(lambda: Path(state(sessions)["folder"]) == folder)
    die(sessions)
    first.close()
    folder.rmdir()
    second = again(cols=140)
    second.wait_for("PS ")
    second.type("\"home: $($PWD.Path -eq $HOME)\"\r")
    second.wait_for("home: True")
    assert "Cannot find path" in second.text()  # and it says why
    second.close()


# --- The other commands ---


def test_the_code_and_the_success_of_a_command_reach_the_prompt():
    """The session puts itself in front of the prompt of the user, which may show both."""
    first = window(cols=140)
    first.wait_for("PS ")
    first.type("$global:HubSession.Prompt = { \"ok=$? code=$LASTEXITCODE> \" }\r")
    first.wait_for("ok=True")
    first.type("cmd /c exit 7\r")
    first.wait_for("ok=False code=7>")
    first.type("'fine'\r")
    first.wait_for("ok=True code=7>")
    first.close()


def test_rename_detach_and_close(sessions):
    first = window()
    first.wait_for("PS ")
    other = window("other")
    other.wait_for("PS ")
    assert "already called other" in hub("rename", "work", "other").stderr
    assert hub("rename", "work", "Play").returncode == 0
    assert hub("rename", "Play", "play").returncode == 0  # only a capital
    assert status() is None and status("play") == "open"
    assert hub("detach", "play").returncode == 0
    first.wait_for("play goes on")
    assert first.console.wait() == 0
    assert status("play") == "waiting"
    assert hub("close", "play", "other").returncode == 0
    other.wait_for("other ended")
    assert listed().startswith("no session")
    first.close()
    other.close()


def test_a_running_session_is_given_an_item(sessions, tmp_path, monkeypatch):
    nodes = tmp_path / "mine" / "notes" / "graph" / "nodes"
    nodes.mkdir(parents=True)
    (nodes / "work.yaml").write_text("- {id: wi-paint-door, type: WorkItem, status: doing, title: Paint}\n"
                                     "- {id: wi-sweep, type: WorkItem, status: todo, title: Sweep}\n", encoding="utf-8")
    monkeypatch.delenv("HUB_BRAIN", raising=False)
    monkeypatch.setenv("BRAIN_PERSONAL", str(tmp_path / "mine"))
    first = Terminal([*HUB, "open", "work", "--shell", POWERSHELL, "--lot", "wi-paint-door"])
    first.wait_for("PS ")
    assert state(sessions)["lot"] == "brain:mine:wi-paint-door"
    done = hub("lot", "work", "--set", "wi-sweep")
    assert done.returncode == 0 and "Sweep" in done.stdout, done.stderr
    first.type("cd C:\\Windows\r")  # the session writes its file again, and keeps the item
    wait_until(lambda: state(sessions)["folder"] == "C:\\Windows")
    assert state(sessions)["lot"] == "brain:mine:wi-sweep"
    first.close()


def test_a_stopped_session_is_renamed_and_forgotten(sessions):
    first = window()
    first.wait_for("PS ")
    die(sessions)
    first.close()
    assert hub("rename", "work", "later").returncode == 0
    assert status("later") == "stopped"
    assert hub("close", "later").returncode == 0
    assert list(sessions.glob("*.json")) == []


def test_no_session_in_a_session():
    first = window(cols=200)
    first.wait_for("PS ")
    first.type(f"& '{sys.executable}' -m shell_hub.cli sessions open inner\r")
    first.wait_for("leave it first, with F12")
    first.type(f"& '{sys.executable}' -m shell_hub.cli sessions detach\r")
    first.wait_for("work goes on")
    first.close()


def test_a_program_that_ends_at_once_is_still_seen():
    first = window(program=["cmd", "/c", "echo too fast& exit 3"])
    first.wait_for("too fast")
    first.wait_for("work ended, exit code 3")
    assert first.console.wait() == 3
    assert status() is None
    first.close()


def test_the_name_is_that_of_the_folder(tmp_path, monkeypatch):
    folder = tmp_path / "my project.v2"
    folder.mkdir()
    monkeypatch.chdir(folder)
    first = Terminal([*HUB, "open", "--shell", POWERSHELL])
    first.wait_for("PS ")
    assert status("my-project-v2") == "open"
    first.close()
    hub("close", "my-project-v2")


# --- Who may reach a session ---


def test_the_pipe_and_the_folder_are_for_their_user_alone(tmp_path, monkeypatch):
    monkeypatch.setenv("HUB_SESSIONS", str(tmp_path / "private"))
    first = window()
    first.wait_for("PS ")
    held = state(tmp_path / "private")
    folder = rules_of(str(tmp_path / "private"), 1)
    for everybody in (";WD)", ";BU)", ";AU)", ";AN)"):
        assert "D:P" in folder and everybody not in folder
    rules = rules_of(held["address"], 6)
    assert "D:P(A;;" in rules and rules.count("(A;") == 2
    assert all(everybody not in rules for everybody in (";WD)", ";BU)", ";AU)", ";AN)"))
    if ctypes.windll.shell32.IsUserAnAdmin():
        assert "(ML;;NWNR;;;HI)" in rules
    first.close()
    hub("close", "work")


def rules_of(name, kind):
    """Who may open this file (1) or this pipe (6), as Windows writes it."""
    advapi32 = ctypes.WinDLL("advapi32")
    advapi32.ConvertSecurityDescriptorToStringSecurityDescriptorW.argtypes = [
        ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, ctypes.c_void_p]
    handle = wintypes.HANDLE(open_pipe(name)) if kind == 6 else None
    descriptor, text = ctypes.c_void_p(), wintypes.LPWSTR()
    asked = 0x4 | 0x10  # the list of rights, and the level
    if handle:
        assert advapi32.GetSecurityInfo(handle, kind, asked, None, None, None, None, ctypes.byref(descriptor)) == 0
        kernel32.CloseHandle(handle)
    else:
        assert advapi32.GetNamedSecurityInfoW(name, kind, asked, None, None, None, None, ctypes.byref(descriptor)) == 0
    assert advapi32.ConvertSecurityDescriptorToStringSecurityDescriptorW(
        descriptor, 1, asked, ctypes.byref(text), None)
    return text.value


def open_pipe(address):
    """Its handle, or the error of Windows."""
    opening = ctypes.WinDLL("kernel32", use_last_error=True).CreateFileW
    opening.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                        wintypes.DWORD, wintypes.HANDLE]
    opening.restype = wintypes.HANDLE
    handle = opening(address, 0xC0000000, 0, None, 3, 0, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    return handle


@contextlib.contextmanager
def as_an_ordinary_program():
    """This thread with the level that Windows gives to a program not run as administrator."""
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    current = ctypes.WinDLL("kernel32").GetCurrentProcess
    current.restype = wintypes.HANDLE
    mine, lowered, level = wintypes.HANDLE(), wintypes.HANDLE(), ctypes.c_void_p()
    assert advapi32.OpenProcessToken(wintypes.HANDLE(current()), 0x2 | 0x8, ctypes.byref(mine))
    assert advapi32.DuplicateTokenEx(mine, 0x4 | 0x8 | 0x80, None, 2, 2, ctypes.byref(lowered))  # to impersonate
    assert advapi32.ConvertStringSidToSidW("S-1-16-8192", ctypes.byref(level))  # medium

    class Label(ctypes.Structure):
        _fields_ = [("sid", ctypes.c_void_p), ("attributes", wintypes.DWORD)]

    label = Label(level, 0x20)
    assert advapi32.SetTokenInformation(lowered, 25, ctypes.byref(label), ctypes.sizeof(label))
    assert advapi32.SetThreadToken(None, lowered)
    try:
        yield
    finally:
        advapi32.RevertToSelf()


def test_an_ordinary_program_cannot_type_in_the_shell_of_an_administrator(sessions):
    if not ctypes.windll.shell32.IsUserAnAdmin():
        pytest.skip("this test runs without the rights of an administrator")
    first = window()
    first.wait_for("PS ")
    address = state(sessions)["address"]
    kernel32.CloseHandle(wintypes.HANDLE(open_pipe(address)))
    with as_an_ordinary_program(), pytest.raises(PermissionError):
        open_pipe(address)
    first.close()


def test_windows_powershell_finds_its_modules_when_opened_from_the_other():
    """Its modules are not those of PowerShell 7, whose list would come along in the environment."""
    if not shutil.which("pwsh"):
        pytest.skip("no PowerShell 7 here")
    first = Terminal(["pwsh", "-NoProfile", "-Command", *HUB, "open", "work", "--shell", "powershell"])
    first.wait_for("PS ")
    first.type("(Get-Acl C:\\).GetType().Name\r")
    first.wait_for("DirectorySecurity")
    first.close()
