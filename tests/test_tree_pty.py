"""Ctrl+T for real: a shell in tmux, the pane it opens beside, and the keys a person would press."""

import os
import shutil
import subprocess
import sys
import time

import pytest

pytestmark = pytest.mark.skipif(sys.platform == "win32" or not shutil.which("tmux") or not shutil.which("hub"),
                                reason="needs tmux and an installed hub")

SHELLS = {"bash": ["bash", "--norc", "--noprofile", "-i"], "zsh": ["zsh", "-f", "-i"],
          "pwsh": ["pwsh", "-NoProfile", "-NoLogo"]}


class Tmux:
    def __init__(self, folder, env):
        self.socket, self.env = str(folder / "tmux"), env

    def __call__(self, *words):
        return subprocess.run(["tmux", "-S", self.socket, "-f", os.devnull, *words], env=self.env, cwd=self.env["START"],
                              capture_output=True, text=True, encoding="utf-8").stdout

    def panes(self):
        return self("list-panes", "-t", "t", "-F", "#{pane_id}").split()

    def text(self, pane):
        return self("capture-pane", "-p", "-J", "-t", pane)

    def until(self, holds, seconds=30):
        end = time.time() + seconds
        while not holds():
            assert time.time() < end, "\n=====\n".join(self.text(pane) for pane in self.panes())
            time.sleep(0.2)


@pytest.mark.parametrize("shell", sorted(SHELLS))
def test_the_pane_opens_follows_places_and_closes(shell, hub_home, tmp_path):
    if not shutil.which(SHELLS[shell][0]):
        pytest.skip(f"{shell} is not installed here")
    if shell == "bash" and sys.platform == "darwin":
        pytest.skip("bash 3 cannot bind a key to a function that edits the line")
    top = tmp_path / "site"
    (top / "far away").mkdir(parents=True)
    (top / "file.txt").touch()
    subprocess.run(["git", "init", "-q", str(top)], check=True)
    env = {**os.environ, "HUB_HOME": str(hub_home), "PS1": "ready> ", "TERM": "xterm-256color", "START": str(top),
           "HOME": str(tmp_path), "LC_ALL": "C.UTF-8"}
    for name in ("HUB_NO_TTY", "HUB_LANG", "TMUX", "HUB_QUERY"):
        env.pop(name, None)
    tmux = Tmux(tmp_path, env)
    tmux("new-session", "-d", "-s", "t", "-x", "140", "-y", "30", *SHELLS[shell])
    try:
        main = tmux.panes()[0]
        tmux.until(lambda: ("PS " if shell == "pwsh" else "ready> " if shell == "bash" else "%") in tmux.text(main), 60)
        script = "$env:HUB_HOME/shell/tree.ps1" if shell == "pwsh" else f"$HUB_HOME/shell/tree.{shell}"
        tmux("send-keys", "-t", main, f'. "{script}"; echo loa"ded"', "Enter")
        tmux.until(lambda: "\nloaded" in tmux.text(main))

        tmux("send-keys", "-t", main, "C-t")
        tmux.until(lambda: len(tmux.panes()) == 2)
        side = tmux.panes()[1]
        tmux.until(lambda: "far away ?" not in tmux.text(side) and "file.txt ?" in tmux.text(side))

        tmux("send-keys", "-t", side, "Down", "Enter")  # the folder
        # On Windows, PowerShell takes it by itself: see smoke_tree_windows.py.
        tmux.until(lambda: "Ctrl+T in the terminal" in tmux.text(side))
        tmux("send-keys", "-t", main, "C-t")
        tmux.until(lambda: f"cd '{top}/far away'" in tmux.text(main))
        time.sleep(1)
        assert "far away ◂" not in tmux.text(side), "the cd ran before Enter was pressed"
        tmux("send-keys", "-t", main, "Enter")
        tmux.until(lambda: "far away ◂" in tmux.text(side))  # the tree follows

        tmux("send-keys", "-t", main, "echo got=")
        tmux("send-keys", "-t", side, "End", "Enter")  # the file, for a line begun
        tmux.until(lambda: "Ctrl+T in the terminal" in tmux.text(side))
        tmux("send-keys", "-t", main, "C-t")
        tmux.until(lambda: f"echo got={top}/file.txt" in tmux.text(main))
        assert len(tmux.panes()) == 2

        tmux("send-keys", "-t", main, "C-t")
        tmux.until(lambda: len(tmux.panes()) == 1)
        assert not list((hub_home / "tree").iterdir())
        tmux("send-keys", "-t", main, "C-t")  # and once more, to end with the shell
        tmux.until(lambda: len(tmux.panes()) == 2)
        side = tmux.panes()[1]
        tmux.until(lambda: "file.txt" in tmux.text(side))
        tmux("kill-pane", "-t", main)
        tmux.until(lambda: not tmux.panes(), 15)
    finally:
        tmux("kill-server")
