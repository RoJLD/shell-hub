"""Sessions on a server: what is sent there, and on Linux and macOS a real sshd with a real tmux."""

import contextlib
import os
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import time

import pytest

from shell_hub.cli import main
from shell_hub.errors import StoreError
from shell_hub.sessions import ssh

posix = pytest.mark.skipif(sys.platform == "win32", reason="needs sh")


@pytest.mark.parametrize("host, name", [
    ("server", "server"), ("me@server", "server"), ("me@srv.example.org", "srv-example-org"),
    ("ssh://me@server:2222", "server"), ("ssh://server", "server"), ("con", "main"),
])
def test_the_name_of_a_server(host, name):
    assert ssh.session_name(host) == name


@pytest.mark.parametrize("host", ["", "-oProxyCommand=evil", "a b", "a\nb"])
def test_a_server_that_ssh_would_misread_is_refused(host):
    with pytest.raises(StoreError):
        ssh.checked_host(host)


def test_the_command_line(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda name: f"/bin/{name}")
    command = ssh.attach_command("me@server", "work")
    assert command[:2] == ["/bin/ssh", "-t"] and command[-3:-1] == ["--", "me@server"]
    assert ssh.host_of(command) == "me@server"


def test_a_computer_without_ssh_says_so(monkeypatch, capsys):
    monkeypatch.setattr(shutil, "which", lambda name: None)
    assert main(["sessions", "list", "--ssh", "server"]) == 2
    assert "ssh was not found" in capsys.readouterr().err


def test_neither_a_shell_nor_a_program_with_a_server(capsys):
    assert main(["sessions", "open", "work", "--ssh", "server", "--shell", "bash"]) == 2
    assert main(["sessions", "open", "--ssh", "server", "work", "--", "vim"]) == 2
    assert capsys.readouterr().err.count("neither a shell nor a program") == 2


def test_the_list_of_a_server():
    text = ("Welcome to this server\n"
            "tmux|1|1000|work|/home/me\ntmux|0|400|a b|/tmp/a|b\n"
            "zellij|\x1b[32;1mquiet-cat\x1b[m [Created 2h 3m ago] \n"
            "zellij|old [Created 3days ago] (EXITED - attach to resurrect)\n"
            "now|1060\n")
    assert ssh.read_list(text, 0) == [
        ssh.Remote("work", "open", 60, "tmux", "/home/me"),
        ssh.Remote("a b", "waiting", 660, "tmux", "/tmp/a|b"),
        ssh.Remote("quiet-cat", "-", "2h 3m", "zellij", ""),
        ssh.Remote("old", "stopped", "3days", "zellij", ""),
    ]
    assert ssh.read_list("now|5\n", 0) == []
    assert ssh.read_list("none\nnow|5\n", 0) is None


# --- What the server runs, with tmux and Zellij that only say how they were called ---


@pytest.fixture
def server(tmp_path, monkeypatch):
    """`server(tmux=..., zellij=...)` runs the script where each exists if given; the text is the session it holds."""
    def run(name="work", **programs):
        tools = tmp_path / "bin"
        tools.mkdir()
        for tool in ("sh", "grep"):
            (tools / tool).symlink_to(shutil.which(tool))
        fakes = {
            "tmux": '#!/bin/sh\n[ "$1" = has-session ] && { [ "$3" = "=$HELD" ]; exit; }\necho tmux "$@"\n',
            "zellij": '#!/bin/sh\n[ "$1" = list-sessions ] && { echo "$HELD"; exit; }\necho zellij "$@"\n',
            "shell": '#!/bin/sh\necho shell "$@"\n',
        }
        for each in ("shell", *programs):
            held = shlex.quote(programs.get(each) or "")
            (tools / each).write_text(fakes[each].replace("\n", f"\nHELD={held}\n", 1))
            (tools / each).chmod(0o755)
        script = ssh.attach_script(name)
        return subprocess.run(["sh", "-c", script], capture_output=True, text=True, check=True,
                              env={"PATH": str(tools), "SHELL": str(tools / "shell")}).stdout

    return run


@posix
@pytest.mark.parametrize("programs, ran", [
    ({"tmux": ""}, "tmux -u new-session -A -s work\n"),
    ({"zellij": ""}, "zellij attach --create work\n"),
    ({"tmux": "", "zellij": ""}, "tmux -u new-session -A -s work\n"),
    ({"tmux": "", "zellij": "work"}, "zellij attach --create work\n"),
    ({"tmux": "", "zellij": "work2"}, "tmux -u new-session -A -s work\n"),
    ({"tmux": "work", "zellij": "work"}, "tmux -u new-session -A -s work\n"),
])
def test_which_one_is_joined(server, programs, ran):
    assert server(**programs) == ran


@posix
def test_a_server_with_neither_gives_a_shell_and_says_so(server, monkeypatch):
    monkeypatch.setenv("HUB_LANG", "fr")  # with an apostrophe
    told, shell = server().splitlines()
    assert told == "ni tmux ni Zellij sur ce serveur : ce qui tourne ici s'arrête si la connexion est coupée"
    assert shell == "shell -l"


# --- A real server ---


@pytest.fixture
def sshd(tmp_path, monkeypatch):
    """A server of this user on this computer, reached with `ssh here`."""
    program = shutil.which("sshd", path="/usr/sbin:/usr/local/sbin:" + os.environ["PATH"])
    if sys.platform == "win32" or not (program and shutil.which("tmux") and shutil.which("ssh")):
        pytest.skip("needs sshd and tmux")
    if os.getuid() == 0:
        os.makedirs("/run/sshd", exist_ok=True)
    for key in ("host", "mine"):
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(tmp_path / key)], check=True)
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    (tmp_path / "tmux").mkdir()
    (tmp_path / "sshd_config").write_text(
        f"Port {port}\nListenAddress 127.0.0.1\nHostKey {tmp_path}/host\nPidFile none\nUsePAM no\n"
        f"AuthorizedKeysFile {tmp_path}/mine.pub\nStrictModes no\nSetEnv TMUX_TMPDIR={tmp_path}/tmux\n")
    (tmp_path / "config").write_text(
        f"Host here\n HostName 127.0.0.1\n Port {port}\n IdentityFile {tmp_path}/mine\n IdentitiesOnly yes\n"
        f" StrictHostKeyChecking no\n UserKnownHostsFile {tmp_path}/known\n LogLevel ERROR\n")
    wrapper = tmp_path / "bin" / "ssh"
    wrapper.parent.mkdir()
    wrapper.write_text(f"#!/bin/sh\nexec {shutil.which('ssh')} -F {tmp_path}/config \"$@\"\n")
    wrapper.chmod(0o755)
    monkeypatch.setenv("PATH", f"{wrapper.parent}:{os.environ['PATH']}")
    monkeypatch.setenv("TERM", "xterm-256color")
    server = subprocess.Popen([program, "-D", "-e", "-f", str(tmp_path / "sshd_config")])
    for _ in range(100):
        with contextlib.suppress(OSError), socket.create_connection(("127.0.0.1", port), 1):
            break
        time.sleep(0.05)
    yield tmp_path
    subprocess.run(["tmux", "kill-server"], env={**os.environ, "TMUX_TMPDIR": str(tmp_path / "tmux")},
                   capture_output=True)
    server.terminate()
    server.wait()


class Tab:
    """A terminal where `hub sessions open` was typed."""

    def __init__(self, *words, windows=False):
        import pty

        code = ("import sys; from shell_hub.sessions import ssh; from shell_hub.cli import main; "
                f"ssh.attach_script.__defaults__ = ({windows},); main(['sessions', 'open', *sys.argv[1:]])")
        self.pid, self.fd = pty.fork()
        if not self.pid:
            os.execv(sys.executable, [sys.executable, "-c", code, *words])
        self.seen = b""

    def type(self, text):
        os.write(self.fd, text.encode())

    def wait_for(self, text, seconds=20):
        import select

        deadline = time.monotonic() + seconds
        while text.encode() not in self.seen:
            assert time.monotonic() < deadline, self.seen
            if select.select([self.fd], [], [], 0.2)[0]:
                with contextlib.suppress(OSError):
                    self.seen += os.read(self.fd, 65536)

    def close(self):
        os.kill(self.pid, signal.SIGHUP)
        os.close(self.fd)
        os.waitpid(self.pid, 0)


def test_a_session_on_a_server_outlives_the_connection(sshd, capfd):
    assert main(["sessions", "list", "--ssh", "here"]) == 0
    assert "no session on here" in capfd.readouterr().out

    first = Tab("work", "--ssh", "here")
    first.wait_for("[work]")  # the status line of tmux
    first.type("kept=$((40+2)); echo ready-$kept\r")
    first.wait_for("ready-42")
    assert main(["sessions", "list", "--ssh", "here"]) == 0
    name, status, _, _, kind, *_ = capfd.readouterr().out.split()
    assert (name, status, kind) == ("work", "open", "tmux")

    first.close()
    deadline = time.monotonic() + 10
    while main(["sessions", "list", "--ssh", "here"]) == 0 and "waiting" not in capfd.readouterr().out:
        assert time.monotonic() < deadline
        time.sleep(0.1)

    second = Tab("work", "--ssh", "here")
    second.type("echo again-$kept\r")
    second.wait_for("again-42")
    second.close()


def test_a_window_of_windows_goes_through_another_session(sshd, capfd):
    """What the terminal answers twice to tmux must not be typed in the shell, nor any session be left behind."""
    for turn in ("made", "found"):
        tab = Tab("work", "--ssh", "here", windows=True)
        tab.wait_for("\x1b[c")  # tmux asks what the terminal is
        tab.wait_for("\x1b[5n")
        time.sleep(1.5)  # a slow line
        assert b"[work]" not in tab.seen
        tab.type("\x1b[?61;6;7c\x1b[>0;10;1c" * 2 + "\x1b[0n")
        tab.wait_for("[work]")
        tab.type(f"echo {turn}-$((40+2))\r")
        tab.wait_for(f"{turn}-42")
        after = tab.seen[tab.seen.index(b"[work]"):]
        assert b"61;6" not in after and b"not found" not in after
        capfd.readouterr()
        assert main(["sessions", "list", "--ssh", "here"]) == 0
        assert [line.split()[0] for line in capfd.readouterr().out.splitlines()] == ["work"]
        tab.close()


def test_a_server_that_does_not_answer(sshd, capfd):
    assert main(["sessions", "list", "--ssh", "ssh://127.0.0.1:1"]) == 2
    assert "ssh ended with code 255" in capfd.readouterr().err
