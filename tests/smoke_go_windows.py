"""Ctrl+O and the Wave button in a real Windows console, with the real yazi and zoxide.

Run by .github/workflows/windows-folders.yml, or by hand on Windows: python -m pip install pywinpty pyte, put yazi and zoxide on the PATH, then
    python tests/smoke_go_windows.py [powershell|pwsh ...]
Everything is written in a temporary folder: neither your profile, nor ~/.hub, nor zoxide's memory is touched.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import pyte
from winpty import PtyProcess

MARK = "picked-ok-42"
# Without this, PSReadLine writes what is typed here in the real history of the user, even with -NoProfile.
NO_HISTORY = "Set-PSReadLineOption -HistorySaveStyle SaveNothing"


class Screen(pyte.Screen):
    def report_device_status(self, mode, **_):
        """yazi asks for a private report, which pyte does not know."""


class Console:
    def __init__(self, argv, env, cwd):
        self.process = PtyProcess.spawn(argv, dimensions=(40, 160), env=env, cwd=str(cwd))
        self.screen = Screen(160, 40)
        self.stream = pyte.Stream(self.screen)
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        while True:
            try:
                data = self.process.read(65536)
            except (EOFError, OSError):
                return
            self.stream.feed(data)
            if "\x1b[6n" in data:
                at = self.screen.cursor
                self.process.write(f"\x1b[{at.y + 1};{at.x + 1}R")

    def rows(self):
        return [row.rstrip() for row in list(self.screen.display) if row.strip()]

    def until(self, what, holds, seconds=30.0):
        end = time.time() + seconds
        while time.time() < end:
            if holds("".join(self.screen.display), self.rows()):
                print(f"  ok  {what}")
                time.sleep(0.7)
                return
            time.sleep(0.2)
        print("\n".join(self.rows()))
        raise SystemExit(f"  FAILED  {what}")

    def send(self, keys):
        self.process.write(keys)

    def close(self):
        self.process.terminate(force=True)


def ctrl_o(shell, env, root):
    project = root / "my project"
    console = Console([shell, "-NoProfile", "-NoLogo", "-NoExit", "-Command", NO_HISTORY], env, root / "start")
    try:
        console.until("prompt", lambda text, rows: "PS " in text, 60)
        console.send("Invoke-Expression (& hub go --init pwsh | Out-String)\r")
        console.send('echo loa"ded"-7\r')
        console.until("Ctrl+O is loaded", lambda text, rows: "loaded-7" in rows, 60)
        console.send("proj\x0f")
        console.until("yazi opens in the folder zoxide knows", lambda text, rows: "inside" in text and "NOR" in text)
        console.send("\x1b[C")
        time.sleep(1.5)
        console.send("q")
        wanted = f"> cd '{project / 'inside'}'"
        console.until("the cd is on the line", lambda text, rows: wanted in text)
        console.send("\r")
        console.until("Enter goes there", lambda text, rows: rows[-1].endswith("my project\\inside>")
                      or any(row.startswith(f"PS {project / 'inside'}>") for row in rows))
        console.send("git status\x0f")
        console.until("a command is kept, and told why",
                      lambda text, rows: "zoxide knows no folder" in text
                      and sum("> git status" in row for row in rows) >= 1)
    finally:
        console.close()


def wave(shell, env, root):
    start = root / "start.ps1"
    start.write_text(NO_HISTORY + "\nInvoke-Expression (& hub wave --start pwsh | Out-String)", encoding="utf-8")
    console = Console([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-NoExit", "-File", str(start)], env, root)
    try:
        console.until("the picker opens by itself", lambda text, rows: "hub> " in text, 60)
        console.send("say-mark")
        time.sleep(1.5)
        console.send("\r")
        console.until("the command is on the line",
                      lambda text, rows: any(r.startswith("PS ") and r.endswith(f"> echo {MARK}") for r in rows))
        if MARK in console.rows():
            raise SystemExit("  FAILED  the command ran by itself")
        console.send("\r")
        console.until("Enter runs it", lambda text, rows: MARK in rows)
    finally:
        console.close()


def main():
    for tool in ("hub", "yazi", "zoxide"):
        print(f"{tool}: {shutil.which(tool) or sys.exit(tool + ' is not on the PATH')}")
    shells = sys.argv[1:] or [s for s in ("powershell", "pwsh") if shutil.which(s)]
    root = Path(tempfile.mkdtemp(prefix="hub-go-smoke-")).resolve()
    for folder in ("start", "my project/inside", "hub/recipes", "zoxide", "yazi"):
        (root / folder).mkdir(parents=True)
    (root / "hub" / "recipes" / "local.yaml").write_text(
        f"- id: say-mark\n  intent: Say the mark\n  variants:\n    any: echo {MARK}\n", encoding="utf-8")
    env = {**os.environ, "HUB_HOME": str(root / "hub"), "_ZO_DATA_DIR": str(root / "zoxide"),
           "YAZI_CONFIG_HOME": str(root / "yazi"), "HUB_PICKER": "builtin"}
    for name in ("HUB_NO_TTY", "HUB_LANG", "HUB_SHELL", "HUB_QUERY", "MSYSTEM"):
        env.pop(name, None)
    subprocess.run(["zoxide", "add", str(root / "my project")], env=env, check=True)
    for shell in shells:
        print(f"{shell}: Ctrl+O")
        ctrl_o(shell, env, root)
        print(f"{shell}: Wave button")
        wave(shell, env, root)
    print(f"everything works; you can delete {root}")


if __name__ == "__main__":
    main()
