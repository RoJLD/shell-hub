"""The marks of session.bash, from a real bash on a terminal to what is kept."""

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

if sys.platform == "win32":
    pytest.skip("needs a Unix terminal; tests/test_output_windows.py does it on Windows", allow_module_level=True)

from shell_hub.sessions.outputs import Outputs
from shell_hub.sessions.record import Recorder

SCRIPT = Path(__file__).parents[1] / "src" / "shell_hub" / "shell" / "session.bash"
BASH = shutil.which("bash")
MARK = "ab" * 16


def version():
    out = subprocess.run([BASH, "-c", "echo ${BASH_VERSINFO[0]}${BASH_VERSINFO[1]}"], capture_output=True, text=True)
    return int(out.stdout)


@pytest.mark.skipif(not BASH or version() < 44, reason="needs bash 4.4 or later")
@pytest.mark.parametrize("prompt", [r"\$ ", r"\[\e[1;32m\]\u:\w\[\e[0m\]\$ ", r"\n\[\e[31m\]>\[\e[0m\]"])
def test_bash_says_each_command(tmp_path, prompt):
    import pty

    (tmp_path / ".bashrc").write_text(
        f"PS1='{prompt}'\nHISTCONTROL=ignoreboth\nHISTFILE=~/lines\nPROMPT_COMMAND='theirs=$?'\n")
    (tmp_path / "lines").write_text("echo before\n")
    parent, child = pty.openpty()
    shell = subprocess.Popen(
        [BASH, "--rcfile", str(SCRIPT), "-i"], stdin=child, stdout=child, stderr=child, cwd=tmp_path,
        start_new_session=True, env={"HOME": str(tmp_path), "PATH": os.environ["PATH"], "TERM": "xterm",
                                     "LANG": "C.UTF-8", "HUB_SESSION_MARK": MARK})
    os.close(child)
    recorder = Recorder("work", "1", [BASH], 80, 24, MARK, path=tmp_path / "outputs.db")
    data = b""

    def until(count):
        """Until so many prompts came, each after the end of a command."""
        nonlocal data
        deadline = time.monotonic() + 20
        while data.count(b"]133;D;") < count or not data.endswith((b" ", b"m", b"l", b"h")):
            assert time.monotonic() < deadline, data
            try:
                read = os.read(parent, 4096)
            except OSError:
                return
            data += read
            recorder.feed(read)

    typed = [
        "echo before", "echo hello; false", "ls /nowhere", "ls /nowhere", " echo hidden", 'printf "a\\nb"', "echo $theirs é \\\\",
        "for i in 1 2; do\r echo n$i\rdone", "mkdir sub && cd sub", "true",
    ]
    until(1)
    for count, line in enumerate(typed, 2):
        os.write(parent, line.encode() + b"\r")
        until(count)
    os.write(parent, b"exit 4\r")
    shell.wait(20)
    time.sleep(0.1)
    until(99)
    os.close(parent)
    recorder.close(4)

    outputs = Outputs(tmp_path / "outputs.db")
    found = [(done.command, done.code, outputs.lines(done.id)) for done in reversed(outputs.find())]
    folders = [done.folder for done in reversed(outputs.find())]
    outputs.close()
    missing = found[2][2]
    assert "/nowhere" in missing[0]
    assert found == [
        ("echo before", 0, ["before"]),  # the last line of the history file
        ("echo hello; false", 1, ["hello"]),
        ("ls /nowhere", 2, missing),
        ("ls /nowhere", 2, missing),  # typed again: bash does not add it to its history
        ('printf "a\\nb"', 0, ["a", "b"]),
        ("echo $theirs é \\\\", 0, ["0 é \\"]),
        ("for i in 1 2; do  echo n$i; done", 0, ["n1", "n2"]),
        ("mkdir sub && cd sub", 0, []),
        ("true", 0, []),
        ("exit 4", 4, ["exit"]),
    ]
    assert folders[-3:] == [str(tmp_path), str(tmp_path / "sub"), str(tmp_path / "sub")]
