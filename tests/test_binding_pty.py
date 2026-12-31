"""Ctrl+G in a real terminal: the shell runs in a pseudo-terminal and receives the keys a person would type.

What is checked in each shell: the picker opens on Ctrl+G with the typed words as the search, Enter chooses,
the chosen command lands on the line without being run, and a second Enter runs it.
"""

import os
import select
import shutil
import subprocess
import sys
import time

import pytest

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="needs a POSIX pseudo-terminal")

MARK = "picked-ok-42"
SECOND = "second-ok-43"
# shell -> (how to start it, what to type to load the binding; None when it is loaded at start)
SHELLS = {
    "bash": (["bash", "--norc", "--noprofile", "-i"], '. "$HUB_HOME/shell/hub.bash"'),
    "zsh": (["zsh", "-f", "-i"], '. "$HUB_HOME/shell/hub.zsh"'),
    "fish": (["fish", "--no-config", "-i"], 'source "$HUB_HOME/shell/hub.fish"'),
    "nu": (["nu", "--config", "{binding}"], None),
    "pwsh": (["pwsh", "-NoProfile", "-NoLogo"], '. "$env:HUB_HOME/shell/hub.ps1"'),
}
ASKS_THE_CURSOR = ("pwsh", "nu", "fish")
RECIPES = {
    "one-line": f"- id: say-mark\n  intent: zzmarker unique words\n  variants:\n    any: echo {MARK}\n",
    "two-lines": f"- id: say-mark\n  intent: zzmarker unique words\n  variants:\n"
                 f"    any: |-\n      echo {MARK}\n      echo {SECOND}\n",
    "script": "format: 3\nrecipes:\n- id: say-mark\n  intent: zzmarker unique words\n  variants:\n"
              + "".join(f"    {shell}:\n    - echo {MARK}\n    - echo {SECOND}\n" for shell in SHELLS),
}


class Terminal:
    """A shell in a pseudo-terminal. With pyte installed, the screen is kept as a person would see it."""

    def __init__(self, argv, env):
        import pty

        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            os.execvpe(argv[0], argv, env)
        self.seen = b""
        self.screen = self.stream = None
        try:
            import pyte
        except ImportError:
            return
        self.screen = pyte.Screen(120, 40)
        self.stream = pyte.ByteStream(self.screen)
        import fcntl
        import struct
        import termios

        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 120, 0, 0))

    def read(self, seconds):
        end = time.time() + seconds
        while time.time() < end:
            ready, _, _ = select.select([self.fd], [], [], 0.1)
            if not ready:
                continue
            try:
                data = os.read(self.fd, 65536)
            except OSError:
                return
            self.seen += data
            if self.stream:
                self.stream.feed(data)
                if b"\x1b[6n" in data:  # PSReadLine asks where the cursor is
                    at = self.screen.cursor
                    os.write(self.fd, f"\x1b[{at.y + 1};{at.x + 1}R".encode())

    def rows(self):
        return [line.rstrip() for line in self.screen.display]

    def wait_for(self, text, seconds=20):
        end = time.time() + seconds
        while time.time() < end:
            if text.encode() in self.seen:
                return True
            self.read(0.3)
        return False

    def send(self, keys):
        os.write(self.fd, keys.encode())

    def close(self):
        try:
            os.kill(self.pid, 9)
            os.waitpid(self.pid, 0)
        except OSError:
            pass
        os.close(self.fd)

    def ran(self, mark=MARK):
        """True once the command's own output is there: the mark alone on a line."""
        if self.screen:
            return any(row.strip() == mark for row in self.rows())
        text = self.seen.decode("utf-8", "replace").replace("\r", "\n")
        return any(line.strip() == mark for line in text.split("\n"))


@pytest.mark.parametrize("lines", sorted(RECIPES))
@pytest.mark.parametrize("shell", sorted(SHELLS))
def test_ctrl_g_places_the_command_and_enter_runs_it(shell, lines, hub_home, tmp_path):
    argv, load = SHELLS[shell]
    if not shutil.which(argv[0]) or not shutil.which("hub"):
        pytest.skip(f"{argv[0]} or hub is not installed here")
    if shell == "bash":
        major = subprocess.run(["bash", "-c", "echo ${BASH_VERSINFO[0]}"], capture_output=True, text=True).stdout.strip()
        if major.isdigit() and int(major) < 4:
            pytest.skip("bash 3 cannot bind a key to a function that edits the line")
    if shell in ASKS_THE_CURSOR:
        pytest.importorskip("pyte", reason=f"{shell} asks the terminal where its cursor is")
    (hub_home / "recipes" / "local.yaml").write_text(RECIPES[lines], encoding="utf-8")
    binding = tmp_path / "binding"
    if load is None:
        script = subprocess.run(["hub", "shell-init", shell], capture_output=True, text=True, check=True).stdout
        binding.write_text(script, encoding="utf-8")
    argv = [part.replace("{binding}", str(binding)) for part in argv]
    env = dict(os.environ, HUB_HOME=str(hub_home), HUB_NO_FZF="1", TERM="xterm", HOME=str(tmp_path), PS1="$ ",
               XDG_CONFIG_HOME=str(tmp_path / "config"), XDG_DATA_HOME=str(tmp_path / "data"))
    env.pop("HUB_NO_TTY", None)
    term = Terminal(argv, env)
    try:
        term.read(6 if shell == "pwsh" else 3)  # PowerShell is slow to give its first prompt
        if load:
            term.send(load + "\r")
            term.read(6 if shell == "pwsh" else 3)
        term.send("zzmarker")
        term.read(1)
        term.send("\x07")  # Ctrl+G
        assert term.wait_for("1 of "), term.seen[-600:]  # the picker is open and has narrowed to one recipe
        assert b"say-mark" in term.seen
        term.send("\r")  # choose it
        term.read(4)
        assert not term.ran() and not term.ran(SECOND), "the command ran before Enter was pressed"
        if term.screen:  # the picker is erased and the command is on the line
            rows = [row for row in term.rows() if row]
            assert any(f"echo {MARK}" in row for row in rows[-5:]), "\n".join(rows)
            assert not any("[say-mark]" in row for row in rows), "\n".join(rows)
        term.send("\r")
        wanted = [MARK] if lines == "one-line" else [MARK, SECOND]
        if shell == "nu" and lines != "one-line":
            wanted = [SECOND]  # Nushell shows the value of the last statement only
        end = time.time() + 15
        while time.time() < end and not all(term.ran(mark) for mark in wanted):
            term.read(0.5)
        assert all(term.ran(mark) for mark in wanted), term.seen[-800:]
    finally:
        term.close()


@pytest.mark.parametrize("shell, marker", [("fish", "bind \\cg"), ("nu", "keycode: char_g"), ("clink", "luafunc:hub_pick")])
def test_shell_init_knows_the_other_shells(shell, marker, hub_home, capsys):
    from shell_hub.cli import main

    assert main(["shell-init", shell]) == 0
    script = capsys.readouterr().out
    assert marker in script and "never run" in script


def test_bash_3_is_told_instead_of_bound(hub_home, capsys):
    from shell_hub.cli import main

    assert main(["shell-init", "bash"]) == 0
    script = capsys.readouterr().out
    assert 'BASH_VERSINFO[0]:-0}" -ge 4' in script and "needs bash 4 or newer" in script
