"""Ctrl+O and the Wave button in a real terminal, with yazi and wsh played by small scripts."""

import os
import shutil
import sys
import time

import pytest
from test_binding_pty import MARK, SHELLS, Terminal

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="needs a POSIX pseudo-terminal")


def program(folder, name, text):
    folder.mkdir(exist_ok=True)
    path = folder / name
    path.write_text("#!/bin/sh\n" + text, encoding="utf-8")
    path.chmod(0o755)


def environment(home, programs):
    env = {**os.environ, "HUB_HOME": str(home), "PATH": f"{programs}{os.pathsep}{os.environ['PATH']}",
           "PS1": "ready> ", "TERM": "xterm-256color", "HUB_PICKER": "builtin"}
    env.pop("HUB_NO_TTY", None)
    return env


def started(shell, env):
    argv, _ = SHELLS[shell]
    if not shutil.which(argv[0]) or not shutil.which("hub"):
        pytest.skip(f"{argv[0]} or hub is not installed here")
    if shell == "pwsh":
        pytest.importorskip("pyte", reason="PowerShell asks the terminal where the cursor is")
    return Terminal(argv, env)


def until(term, holds, seconds=20):
    end = time.time() + seconds
    while time.time() < end and not holds():
        term.read(0.3)
    return holds()


@pytest.mark.parametrize("shell", ["bash", "pwsh", "zsh"])
def test_ctrl_o_places_the_cd_and_enter_goes_there(shell, hub_home, tmp_path):
    if shell == "bash" and sys.platform == "darwin":
        pytest.skip("bash 3 cannot bind a key to a function that edits the line")
    target = tmp_path / "far away"
    target.mkdir()
    program(tmp_path / "bin", "yazi",
            'test -t 0 && test -t 1 || exit 9\nprintf "browsing\\n"\nread -r answer\n'
            f'printf %s "{target}" > "${{2#--cwd-file=}}"\n')
    term = started(shell, environment(hub_home, tmp_path / "bin"))
    load = {"pwsh": "Invoke-Expression (& hub go --init pwsh | Out-String)"}.get(
        shell, f'eval "$(hub go --init {shell})"')
    try:
        assert term.wait_for("PS " if shell == "pwsh" else "ready> ", 40), term.seen[-600:]
        term.read(1)
        term.send(load + "\r")
        term.send('echo loa"ded"-7\r')  # its output, unlike the line typed, holds the word whole
        assert term.wait_for("loaded-7", 40), term.seen[-600:]
        term.read(1)
        term.send("\x0f")  # Ctrl+O
        assert term.wait_for("browsing"), term.seen[-600:]  # yazi has the terminal, for reading and for writing
        term.send("\r")
        def placed():  # PowerShell colours the words of the line: read the screen when there is one
            if term.screen:
                return f"cd '{target}'" in "".join(term.screen.display)  # joined: a long line is cut in two rows
            return f"cd '{target}'".encode() in term.seen

        assert until(term, placed), term.seen[-600:]
        term.read(2)
        term.send("\r")
        term.read(1)
        term.send("echo at=$PWD=\r")
        assert until(term, lambda: f"at={target}=".encode() in term.seen), term.seen[-800:]
        # a command is not a folder: yazi stays closed, the hub says why, and the line is kept
        term.send("half typed\x0f")
        assert term.wait_for("hub: "), term.seen[-600:]
        term.read(2)
        assert term.seen.count(b"browsing") == 1
        if term.screen:
            assert [row for row in term.rows() if row][-1].endswith("> half typed"), "\n".join(term.rows())
    finally:
        term.close()


def test_the_wave_button_opens_the_picker_and_places_the_command(hub_home, tmp_path):
    from shell_hub.cli import main
    from shell_hub.commands.wave import START

    assert main(["add", "aaa-mark", "Say the mark", "--any", f"echo {MARK}"]) == 0
    program(tmp_path / "bin", "wsh", f'echo "$@" > "{tmp_path}/wsh-said"\n')
    env = environment(hub_home, tmp_path / "bin")
    script = tmp_path / "start.ps1"
    script.write_text(START, encoding="utf-8")
    argv, _ = SHELLS["pwsh"]
    if not shutil.which("pwsh"):
        pytest.skip("pwsh is not installed here")
    pytest.importorskip("pyte", reason="PowerShell asks the terminal where the cursor is")
    term = Terminal([*argv, "-NoExit", "-File", str(script)], env)  # how Wave starts it
    try:
        assert term.wait_for("hub> ", 40), term.seen[-600:]
        term.send("aaa-mark")
        term.read(1)
        term.send("\r")
        assert until(term, lambda: any(row.startswith("PS ") and row.endswith(f"> echo {MARK}") for row in term.rows())), "\n".join(term.rows())
        term.read(2)
        assert not term.ran(), "the command ran before Enter was pressed"
        term.send("\r")
        assert until(term, term.ran), "\n".join(term.rows())
        assert (tmp_path / "wsh-said").read_text().strip() == "setmeta -b this cmd:initscript.pwsh=null"
    finally:
        term.close()
