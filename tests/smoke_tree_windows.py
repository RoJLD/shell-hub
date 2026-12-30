"""Ctrl+T in a real Windows: the pane opens beside the terminal, and what is chosen there lands on the line.

Run by .github/workflows/windows-tree.yml, or by hand on Windows: python -m pip install pywinpty pyte, then
    python tests/smoke_tree_windows.py [powershell|pwsh] [folder for the pictures]
Everything is written in a temporary folder. A window opens on the screen for a few seconds: do not type meanwhile.
"""

from __future__ import annotations

import ctypes
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes
from pathlib import Path

from smoke_go_windows import NO_HISTORY, Console

from shell_hub import pane

kernel32, user32 = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.WinDLL("user32", use_last_error=True)
kernel32.CreateFileW.restype = kernel32.GetConsoleWindow.restype = wintypes.HANDLE


class KeyEvent(ctypes.Structure):
    _fields_ = [("type", wintypes.WORD), ("down", wintypes.BOOL), ("repeat", wintypes.WORD), ("key", wintypes.WORD),
                ("scan", wintypes.WORD), ("char", wintypes.WCHAR), ("state", wintypes.DWORD)]


class ScreenInfo(ctypes.Structure):
    _fields_ = [("size", wintypes._COORD), ("cursor", wintypes._COORD), ("color", wintypes.WORD),
                ("window", wintypes.SMALL_RECT), ("most", wintypes._COORD)]


def in_console_of(pid, name, work):
    """Do something with the console of another process: "CONIN$" for its keys, "CONOUT$" for its screen."""
    kernel32.FreeConsole()
    if not kernel32.AttachConsole(pid):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        handle = wintypes.HANDLE(kernel32.CreateFileW(name, 0xC0000000, 3, None, 3, 0, None))
        try:
            return work(handle)
        finally:
            kernel32.CloseHandle(handle)
    finally:
        kernel32.FreeConsole()


def press(pid, key, char="\0"):
    def work(handle):
        event = KeyEvent(1, True, 1, key, user32.MapVirtualKeyW(key, 0), char, 0x100 if char == "\0" else 0)
        kernel32.WriteConsoleInputW(handle, ctypes.byref(event), 1, ctypes.byref(wintypes.DWORD()))
    in_console_of(pid, "CONIN$", work)


def screen(pid):
    def work(handle):
        info = ScreenInfo()
        kernel32.GetConsoleScreenBufferInfo(handle, ctypes.byref(info))
        rows, width = [], info.window.Right - info.window.Left + 1
        for y in range(info.window.Top, info.window.Bottom + 1):
            text = ctypes.create_unicode_buffer(width + 1)
            kernel32.ReadConsoleOutputCharacterW(handle, text, width, wintypes._COORD(info.window.Left, y),
                                                 ctypes.byref(wintypes.DWORD()))
            rows.append(text.value.rstrip())
        return "\n".join(rows)
    return in_console_of(pid, "CONOUT$", work)


def edges_of_window(pid):
    def work(handle):
        edges = wintypes.RECT()
        window = wintypes.HANDLE(kernel32.GetConsoleWindow())
        if not user32.GetWindowRect(window, ctypes.byref(edges)):
            print(f"      window {window}: {ctypes.WinError(ctypes.get_last_error())}")
        return edges.left, edges.top, edges.right, edges.bottom
    return in_console_of(pid, "CONOUT$", work)


def windows():
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def one(window, _):
        name = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(wintypes.HWND(window), name, 256)
        if "onsole" in name.value or "CASCADIA" in name.value:
            found.append((window, name.value, user32.IsWindowVisible(wintypes.HWND(window))))
        return True

    user32.EnumWindows(one, 0)
    return found


def wait(what, holds, seconds=30.0, show=lambda: ""):
    end = time.time() + seconds
    while not (found := holds()):
        if time.time() > end:
            raise SystemExit(f"{show()}\n  FAILED  {what}")
        time.sleep(0.2)
    print(f"  ok  {what}")
    return found


def picture(to):
    if to:
        subprocess.run(["powershell", "-NoProfile", "-Command", (
            "Add-Type -AssemblyName System.Windows.Forms, System.Drawing; "
            "$b = [Windows.Forms.SystemInformation]::VirtualScreen; $p = New-Object Drawing.Bitmap $b.Width, $b.Height; "
            f"[Drawing.Graphics]::FromImage($p).CopyFromScreen($b.Location, [Drawing.Point]::Empty, $b.Size); $p.Save('{to}')")])


def main():
    shell = sys.argv[1] if len(sys.argv) > 1 else "powershell"
    pictures = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else None
    root = Path(tempfile.mkdtemp(prefix="hub-tree-smoke-")).resolve()
    top = root / "my site"
    (top / "far away").mkdir(parents=True)
    (top / "far away" / "kept.txt").write_text("one", encoding="utf-8")
    (top / "file.txt").write_text("one", encoding="utf-8")
    git = ["git", "-C", str(top), "-c", "user.name=t", "-c", "user.email=t@example.com"]
    for words in (["init", "-q"], ["add", "."], ["commit", "-qm", "first"]):
        subprocess.run([*git, *words], check=True)
    (top / "file.txt").write_text("two", encoding="utf-8")
    env = {**os.environ, "HUB_HOME": str(root / "hub"), "PYTHONIOENCODING": "utf-8"}
    for name in ("HUB_NO_TTY", "HUB_LANG", "HUB_SHELL", "HUB_QUERY", "MSYSTEM"):
        env.pop(name, None)
    subprocess.run(["hub", "init"], env=env, check=True, stdout=subprocess.DEVNULL)
    if pictures:
        pictures.mkdir(parents=True, exist_ok=True)

    print(shell)
    console = Console([shell, "-NoProfile", "-NoLogo", "-ExecutionPolicy", "Bypass", "-NoExit", "-Command", NO_HISTORY],
                      env, top)
    side = 0
    try:
        console.until("prompt", lambda text, rows: "PS " in text, 60)
        console.send('. "$env:HUB_HOME/shell/tree.ps1"\r')
        console.send('echo loa"ded"-7\r')
        console.until("Ctrl+T is loaded", lambda text, rows: "loaded-7" in rows, 60)
        link = pane.Link(root / "hub" / "tree" / str(console.process.pid))
        console.send("\x14")
        side = int(wait("Ctrl+T opens a pane", lambda: link.read("pid"), show=lambda: "\n".join(console.rows())))
        wait("it shows the folder and what git sees as changed",
             lambda: "file.txt M" in screen(side) and "far away" in screen(side), show=lambda: screen(side))
        left, top_edge, right, bottom = edges_of_window(side)
        print(f"      terminal: {json.loads(link.read('pane.json'))['place']}, wt: {shutil.which('wt')}")
        for number, name, seen in windows():
            print(f"      {number:>8} {name} {'seen' if seen else 'hidden'}")
        picture(pictures and pictures / f"{shell}.png")
        print(f"      window: {left},{top_edge} to {right},{bottom}")
        if right - left != pane.WIDTH:
            raise SystemExit("  FAILED  the window has the width of a pane")

        press(side, 0x28)  # down, to the folder
        press(side, 0x0D, "\r")
        wanted = f"> cd '{top / 'far away'}'"
        console.until("Enter there puts the cd on the line, by itself", lambda text, rows: rows[-1].endswith(wanted))
        time.sleep(1)
        if "far away ◂" in screen(side):
            raise SystemExit("  FAILED  the cd ran by itself")
        console.send("\r")
        wait("Enter in the shell goes there, and the tree follows", lambda: "far away ◂" in screen(side),
             show=lambda: screen(side))

        console.send("echo got=")
        press(side, 0x23)  # end, to the file
        press(side, 0x0D, "\r")
        wait("a line begun is left alone, and the pane says what to do",
             lambda: "Ctrl+T in the terminal" in screen(side), show=lambda: screen(side))
        if not console.rows()[-1].endswith("> echo got="):
            raise SystemExit("\n".join(console.rows()) + "\n  FAILED  the line was touched")
        console.send("\x14")
        console.until("Ctrl+T adds the path to it",
                      lambda text, rows: rows[-1].endswith(f"> echo got='{top / 'file.txt'}'"))
        console.send("\x14")
        wait("Ctrl+T closes the pane", lambda: not pane.alive(side) and not link.folder.exists())

        console.send("\x1b\x14")
        side = int(wait("and opens it again", lambda: link.read("pid")))
    finally:
        console.close()
    wait("the pane closes with its shell", lambda: not pane.alive(side), 15)
    print(f"everything works; you can delete {root}")


if __name__ == "__main__":
    main()
