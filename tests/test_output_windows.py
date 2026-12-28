"""hub output on a real Windows: what is kept of a session, in each of its shells."""

import os
import shutil
import subprocess
import sys

import pytest

if sys.platform != "win32":
    pytest.skip("needs a Windows pseudoconsole", allow_module_level=True)
if not os.environ.get("CI") and not os.environ.get("HUB_TEST_SESSIONS"):
    pytest.skip("types in the PowerShell history of this user: set HUB_TEST_SESSIONS=1 to accept it",
                allow_module_level=True)

from session_terminal import Terminal
from test_sessions_windows import HUB, POWERSHELL, sessions, wait_until  # noqa: F401

from shell_hub.sessions.outputs import Outputs
from shell_hub.sessions.private import HIDDEN

TOKEN = "ghp_" + "a1B2" * 9


class Shell:
    """A session with its window, and what is kept of it."""

    def __init__(self, folder, shell, **size):
        self.window = Terminal([*HUB, "open", "work", "--shell", shell], **size)
        self.path = folder / "records" / "outputs.db"
        self.count = 0

    def run(self, line, prompt=None):
        """Type a line, and wait for its command to be kept, ended."""
        self.window.type(line + "\r")
        self.count += 1
        try:
            wait_until(lambda: self.path.exists() and len(self.ended()) >= self.count, 60)
        except AssertionError:
            print(self.window.text(), "\n", self.window.raw[-3000:])
            raise

    def ended(self):
        outputs = Outputs(self.path)
        try:
            return [(done, outputs.lines(done.id)) for done in reversed(outputs.find(limit=1000))
                    if done.ended is not None]
        finally:
            outputs.close()

    def last(self):
        done, lines = self.ended()[-1]
        return done.command, done.code, lines


@pytest.fixture
def opened(sessions, capsys):  # noqa: F811
    shells = []

    def start(shell, **size):
        shells.append(Shell(sessions, shell, **size))
        return shells[-1]

    yield start
    for each in shells:
        print(each.window.raw[-6000:])
        each.window.close()


@pytest.fixture
def powershell(opened):
    shell = opened(POWERSHELL)
    shell.window.wait_for("PS ")
    shell.window.settle()
    return shell


def test_powershell_codes_and_outputs(powershell):
    powershell.run("'one'; 'two é €'")
    assert powershell.last() == ("'one'; 'two é €'", 0, ["one", "two é €"])
    powershell.run("cmd /c 'echo three& exit 7'")
    assert powershell.last() == ("cmd /c 'echo three& exit 7'", 7, ["three"])
    powershell.run("Get-Item C:\\nowhere")
    command, code, lines = powershell.last()
    assert code == 1 and "nowhere" in " ".join(lines)
    powershell.run("$LASTEXITCODE")  # left as the user's own program set it
    assert powershell.last() == ("$LASTEXITCODE", 0, ["7"])
    powershell.run("cd C:\\Windows")
    powershell.run("$pwd.Path")
    assert powershell.last() == ("$pwd.Path", 0, ["C:\\Windows"])
    assert powershell.ended()[-1][0].folder == "C:\\Windows"


def test_powershell_still_tells_that_the_last_command_failed(powershell):
    """The script of the session runs between two commands: it must not change what $? says."""
    powershell.run("cmd /c 'exit 7'")
    powershell.run("$?")
    assert powershell.last() == ("$?", 0, ["False"])


def test_a_long_output_and_long_lines(powershell):
    powershell.run("1..300 | % { \"line $_\" }")
    assert powershell.last()[2] == [f"line {i}" for i in range(1, 301)]
    powershell.run("'x' * 250; 'end'")
    assert powershell.last()[2] == ["x" * 250, "end"]


def test_programs_that_draw_quickly(powershell):
    """Each output goes to its own command, even when nothing leaves time to draw between two."""
    for i in range(12):
        powershell.run(f"cmd /c 'echo a{i}& echo b{i}'")
    kept = [lines for done, lines in powershell.ended()]
    assert kept == [[f"a{i}", f"b{i}"] for i in range(12)]


def test_a_secret_is_not_kept(powershell, sessions):  # noqa: F811
    powershell.run(f"'before'; ('ghp_' + '{TOKEN[4:]}'); 'after'")
    assert powershell.last()[2] == ["before", HIDDEN, "after"]


def test_the_window_changes_its_size(opened):
    shell = opened(POWERSHELL, cols=100, rows=30)
    shell.window.wait_for("PS ")
    shell.window.settle()
    shell.run("1..5")
    shell.window.console.resize(70, 20)
    shell.window.settle()
    shell.run("1..40")
    assert shell.last()[2] == [str(i) for i in range(1, 41)]


def test_git_bash(opened, tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    (home / ".bashrc").write_text("HISTCONTROL=ignoreboth\nHISTFILE=\n")
    monkeypatch.setenv("HOME", str(home))
    shell = opened("bash")
    shell.window.wait_for("$")
    shell.window.settle()
    shell.run("echo one; echo 'two é €'")
    assert shell.last() == ("echo one; echo 'two é €'", 0, ["one", "two é €"])
    shell.run("(exit 5)")
    shell.run("(exit 5)")
    assert shell.last() == ("(exit 5)", 5, [])
    shell.window.type(" echo not kept\r")
    shell.window.wait_for("\nnot kept")
    shell.run("cd /c/Windows")
    shell.run("seq 200")
    assert shell.last() == ("seq 200", 0, [str(i) for i in range(1, 201)])
    assert shell.ended()[-1][0].folder == "C:/Windows"


@pytest.mark.skipif(not shutil.which("wsl") or subprocess.run(["wsl", "-e", "true"], capture_output=True).returncode,
                    reason="no WSL distribution")
def test_wsl(opened):
    shell = opened("wsl")
    shell.window.wait_for("#", 60)
    shell.window.settle()
    shell.run("echo 'two é €'; false")
    assert shell.last() == ("echo 'two é €'; false", 1, ["two é €"])
    shell.run("seq 200")
    assert shell.last()[2] == [str(i) for i in range(1, 201)]


def test_hub_output_finds_it(powershell, sessions):  # noqa: F811
    powershell.run("cmd /c 'echo connexion refused& exit 3'")
    found = subprocess.run([*HUB[:-1], "output", "REFUSED"], capture_output=True, text=True, encoding="utf-8",
                           env={**os.environ, "HUB_LANG": "en"}, timeout=60)
    assert "code 3" in found.stdout and "1: connexion refused" in found.stdout
