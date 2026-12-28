"""The keys of `hub keys`, pressed on the keyboard of a real Windows Terminal or a real VS Code.

    python tests/smoke_keys_windows.py windows-terminal --program C:/.../WindowsTerminal.exe
    python tests/smoke_keys_windows.py vscode --program C:/.../Code.exe

Run by .github/workflows/terminal-keys.yml. It types in whatever window has the focus: do not run it on a computer
you are using. Windows Terminal must be the zip of its releases, made portable here so that its settings are its own.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

VK = {"ctrl": 0x11, "shift": 0x10, "alt": 0x12, "enter": 0x0D, "escape": 0x1B, "f8": 0x77}
SHELL = "powershell.exe"


def press(*names: str) -> None:
    codes = [VK.get(name) or ord(name.upper()) for name in names]
    for code in codes:
        ctypes.windll.user32.keybd_event(code, 0, 0, 0)
        time.sleep(0.05)
    for code in reversed(codes):
        ctypes.windll.user32.keybd_event(code, 0, 2, 0)
        time.sleep(0.05)


def write(text: str) -> None:
    for char in text:
        press(char)


class Bench:
    def __init__(self, root: Path, shots: Path | None) -> None:
        self.root, self.shots, self.count = root, shots, 0

    def shot(self, name: str) -> None:
        if self.shots:
            from PIL import ImageGrab

            self.count += 1
            self.shots.mkdir(parents=True, exist_ok=True)
            ImageGrab.grab().save(self.shots / f"{self.count:02}-{name}.png")

    def fail(self, what: str) -> None:
        self.shot("failed")
        raise SystemExit(f"  FAILED  {what}")

    def expect(self, mark: str, what: str, seconds: float = 60) -> None:
        end = time.time() + seconds
        while not (self.root / mark).exists():
            if time.time() > end:
                self.fail(what)
            time.sleep(0.3)
        print(f"  ok  {what}")

    def absent(self, mark: str, what: str, seconds: float = 4) -> None:
        time.sleep(seconds)
        if (self.root / mark).exists():
            self.fail(what)
        print(f"  ok  {what}")

    def pick(self) -> None:
        """The picker is open: choose the only recipe, see that it waits, then run it."""
        self.shot("picker")
        write("saymark")
        time.sleep(2)
        press("enter")
        self.absent("picked", "the command waits on the line")
        self.shot("placed")
        press("enter")
        self.expect("picked", "Enter runs it", 20)


def hub_keys(terminal: str):
    return json.loads(subprocess.run(["hub", "keys", terminal], check=True, capture_output=True, encoding="utf-8").stdout)


def windows_terminal(bench: Bench, program: Path, env: dict[str, str]) -> None:
    (program.parent / ".portable").touch()  # settings beside the program, not those of the user
    settings = program.parent / "settings" / "settings.json"
    settings.parent.mkdir(exist_ok=True)
    busy = f"{SHELL} -NoProfile -Command \"New-Item '{bench.root}\\busy'; Start-Sleep 600\""
    settings.write_text(json.dumps({
        "compatibility.reloadEnvironmentVariables": False,  # HUB_HOME below is not in the registry
        "profiles": {"list": [{"name": "busy", "guid": "{11111111-1111-4111-8111-111111111111}", "commandline": busy}]},
        "defaultProfile": "{11111111-1111-4111-8111-111111111111}",
        "actions": [hub_keys("windows-terminal")],
    }), encoding="utf-8")
    subprocess.Popen([str(program)], env=env)
    bench.expect("busy", "the first tab is busy")
    time.sleep(3)
    press("ctrl", "shift", "g")
    time.sleep(20)  # nothing tells from outside that the picker is open
    bench.pick()


def vscode(bench: Bench, program: Path, env: dict[str, str]) -> None:
    start = bench.root / "start.ps1"
    start.write_text(
        "Set-PSReadLineOption -HistorySaveStyle SaveNothing\n"
        "Invoke-Expression (& hub shell-init pwsh | Out-String)\n"
        f"Set-PSReadLineKeyHandler -Chord Ctrl+o -ScriptBlock {{ New-Item '{bench.root}\\ctrl-o' }}\n"
        "$hubPick = ${function:Invoke-HubPick}\n"
        f"function Invoke-HubPick {{ New-Item '{bench.root}\\ctrl-g' -Force | Out-Null; & $hubPick }}\n"
        f"New-Item '{bench.root}\\ready' | Out-Null\n", encoding="utf-8")
    user = bench.root / "code" / "User"
    user.mkdir(parents=True)
    (user / "settings.json").write_text(json.dumps({
        "security.workspace.trust.enabled": False, "workbench.startupEditor": "none", "telemetry.telemetryLevel": "off",
        "update.mode": "none", "workbench.welcomePage.walkthroughs.openOnInstall": False,
        "terminal.integrated.defaultProfile.windows": "hub",
        "terminal.integrated.profiles.windows": {"hub": {
            "path": SHELL, "args": ["-NoProfile", "-ExecutionPolicy", "Bypass", "-NoExit", "-File", str(start)]}},
    }), encoding="utf-8")
    shortcuts = user / "keybindings.json"
    opening = [{"key": "f8", "command": "workbench.action.terminal.new"}]
    shortcuts.write_text(json.dumps(opening), encoding="utf-8")
    subprocess.Popen([str(program), "--user-data-dir", str(bench.root / "code"), "--disable-extensions",
                      "--skip-welcome", "--skip-release-notes", "--new-window", str(bench.root / "folder")], env=env)
    time.sleep(25)
    bench.shot("started")
    press("f8")
    bench.expect("ready", "the terminal of VS Code is open")
    time.sleep(3)
    press("ctrl", "o")
    bench.expect("ctrl-o", "Ctrl+O reaches the shell as VS Code comes", 15)
    press("ctrl", "g")
    bench.absent("ctrl-g", "Ctrl+G does not, as VS Code comes")
    bench.shot("recent-folders")
    press("escape")
    shortcuts.write_text(json.dumps(opening + hub_keys("vscode")), encoding="utf-8")
    time.sleep(5)  # VS Code reads the file again by itself
    press("ctrl", "g")
    bench.expect("ctrl-g", "with the shortcut of the hub, Ctrl+G reaches the shell", 15)
    time.sleep(8)
    bench.pick()


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("terminal", choices=["windows-terminal", "vscode"])
    parser.add_argument("--program", type=Path, required=True)
    parser.add_argument("--shots", type=Path, help="a folder for pictures of the screen")
    args = parser.parse_args()
    root = Path(tempfile.mkdtemp(prefix="hub-keys-smoke-")).resolve()
    (root / "hub" / "recipes").mkdir(parents=True)
    (root / "folder").mkdir()
    (root / "hub" / "recipes" / "local.yaml").write_text(
        f"- id: saymark\n  intent: Say the mark\n  variants:\n    pwsh: New-Item '{root}\\picked'\n", encoding="utf-8")
    env = {**os.environ, "HUB_HOME": str(root / "hub"), "HUB_PICKER": "builtin"}
    for name in ("HUB_NO_TTY", "HUB_LANG", "HUB_SHELL", "HUB_QUERY", "MSYSTEM"):
        env.pop(name, None)
    print(args.terminal)
    run = windows_terminal if args.terminal == "windows-terminal" else vscode
    run(Bench(root, args.shots), args.program.resolve(), env)


if __name__ == "__main__":
    main()
