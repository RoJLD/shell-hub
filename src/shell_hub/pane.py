"""The pane that shows the tree: opened beside the terminal, tied to one shell, and closed with it.

The pane is a program of its own, so it cannot touch the shell. The two talk through a small folder,
`~/.hub/tree/<pid of the shell>`, that holds:
- `pane.json`: what the pane has to know to start, since a new pane may not get our environment;
- `pid`: the process of the pane;
- `at`: the folder the shell is in, written by the shell;
- `wanted`: what was chosen, written by the pane: the text for an empty line, then the text for a line begun.
The folder gone means the pane is closed, whichever side removed it.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path

from . import clipboard, picker, tree
from .errors import StoreError
from .home import hub_home
from .messages import t

EVERY = 2.0  # seconds between two looks at the files and at git
STARTING = 15.0  # seconds a pane may take to come up before it counts as gone
WIDTH = 380  # of a window of our own, in pixels


# --- the folder both sides know ---------------------------------------------------------------------------------


def alive(pid: int) -> bool:
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32")
        kernel32.OpenProcess.restype = wintypes.HANDLE
        process = kernel32.OpenProcess(0x1000, False, pid)  # only to ask how it is
        if not process:
            return False
        code = wintypes.DWORD()
        kernel32.GetExitCodeProcess(wintypes.HANDLE(process), ctypes.byref(code))
        kernel32.CloseHandle(wintypes.HANDLE(process))
        return code.value == 259  # still active
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        pass  # someone else's
    return True


class Link:
    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def read(self, name: str) -> str:
        """"" when it is not there, or while the other side writes it."""
        try:
            return (self.folder / name).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError):
            return ""

    def write(self, name: str, text: str) -> None:
        """In one step: the other side never reads a half."""
        draft = self.folder / f"{name}.tmp"
        draft.write_text(text, encoding="utf-8", newline="\n")
        for left in range(9, -1, -1):
            try:
                os.replace(draft, self.folder / name)
                return
            except PermissionError:  # Windows, while the other side reads it
                if not left:
                    raise
                time.sleep(0.02)

    def take(self) -> list[str]:
        """What the pane wants on the line: the text for an empty line, and the one for a line begun."""
        texts = self.read("wanted").splitlines()
        with contextlib.suppress(OSError):
            (self.folder / "wanted").unlink()
        return texts if len(texts) == 2 else []

    def up(self) -> bool:
        """Is its pane there, or on its way?"""
        pid = self.read("pid")
        if pid.isdecimal():
            return alive(int(pid))
        try:
            return time.time() - (self.folder / "pane.json").stat().st_mtime < STARTING
        except OSError:
            return False

    def remove(self) -> None:
        shutil.rmtree(self.folder, ignore_errors=True)


def links() -> Path:
    return hub_home() / "tree"


def link_of(owner: int) -> Link:
    return Link(links() / str(owner))


def _sweep() -> None:
    """Remove what shells and panes that ended without a word left behind."""
    with contextlib.suppress(OSError):
        for folder in links().iterdir():
            if folder.name.isdecimal() and not alive(int(folder.name)) and not Link(folder).up():
                Link(folder).remove()


# --- a place beside the terminal --------------------------------------------------------------------------------


def _terminal_window() -> tuple[int, str]:
    """The window of the terminal we are in and its kind, as Windows names it. (0, "") when there is none."""
    if sys.platform != "win32":
        return 0, ""
    import ctypes

    user32, kernel32 = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    for function in (kernel32.GetConsoleWindow, user32.GetAncestor, user32.GetForegroundWindow):
        function.restype = ctypes.c_void_p
    # A terminal that is not the console of Windows owns a hidden window made for us. When it does not say so,
    # the window in front is the one where the person has just pressed the key.
    window = user32.GetAncestor(ctypes.c_void_p(kernel32.GetConsoleWindow()), 3)
    if not window or not user32.IsWindowVisible(ctypes.c_void_p(window)):
        window = user32.GetForegroundWindow()
    if not window:
        return 0, ""
    name = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(ctypes.c_void_p(window), name, 256)
    return window, name.value


def _command(folder: Path) -> list[str]:
    start = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, "-m", "shell_hub.cli"]
    return [*start, "tree", "--pane", str(folder)]


def _place() -> dict[str, object]:
    """Where a pane can go from here: {"in": ...}, with what it takes to give the focus back."""
    if os.environ.get("TMUX") and shutil.which("tmux"):
        return {"in": "tmux", "back": os.environ.get("TMUX_PANE", "")}
    if os.environ.get("TERM_PROGRAM") == "waveterm" and shutil.which("wsh"):
        return {"in": "wave"}
    window, kind = _terminal_window()
    if kind == "CASCADIA_HOSTING_WINDOW_CLASS" and shutil.which("wt"):
        return {"in": "wt"}
    if window:
        return {"in": "window", "back": window}
    raise StoreError(t("no way to open a pane from this terminal: run `hub tree --here` in another one beside it, "
                       "or use tmux"))


def _start(place: dict[str, object], command: list[str]) -> None:
    # Started from the hub's own folder: `python -m` would load the modules it finds in that of a project.
    home = str(hub_home())
    flags = 0
    if place["in"] == "tmux":
        command = ["tmux", "split-window", "-h", "-l", "40", "-c", home, shlex.join(command)]
    elif place["in"] == "wave":
        command = ["wsh", "run", "-X", "--delay", "0", "--cwd", home, "--", *command]
    elif place["in"] == "wt":
        # A semicolon would begin another command of wt.
        command = [shutil.which("wt") or "wt", "-w", "0", "split-pane", "-V", "--size", "0.3", "--title", "hub tree",
                   "-d", home.replace(";", "\\;"), *(word.replace(";", "\\;") for word in command)]
    else:
        # conhost by name: else Windows may open a tab of its default terminal, which nobody can put beside.
        command = ["conhost.exe", *command]
        flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
    quiet = {} if flags else dict.fromkeys(("stdin", "stdout", "stderr"), subprocess.DEVNULL)
    try:
        subprocess.Popen(command, cwd=home, creationflags=flags, **quiet)  # type: ignore[call-overload]
    except OSError as exc:
        raise StoreError(t("the pane did not open: {exc}", exc=exc)) from exc


def open_beside(folder: str, shell: str, owner: int) -> None:
    place = _place()
    _sweep()
    link = link_of(owner)
    link.remove()
    link.folder.mkdir(parents=True, exist_ok=True)
    try:
        link.write("pane.json", json.dumps({
            "folder": os.path.abspath(folder), "shell": shell, "owner": owner, "place": place,
            "lang": os.environ.get("HUB_LANG", "")}))
        _start(place, _command(link.folder))
    except (OSError, StoreError):
        link.remove()
        raise


def _go_beside(window: int) -> None:
    """Put our window against that of the terminal: on its right, else on its left, else over its right side."""
    if sys.platform != "win32":
        return
    import ctypes
    from ctypes import wintypes

    class MonitorInfo(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("all", wintypes.RECT), ("free", wintypes.RECT), ("flags", wintypes.DWORD)]

    user32, kernel32 = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    kernel32.GetConsoleWindow.restype = user32.MonitorFromWindow.restype = ctypes.c_void_p
    beside, info = wintypes.RECT(), MonitorInfo(size=ctypes.sizeof(MonitorInfo))
    screen = user32.MonitorFromWindow(ctypes.c_void_p(window), 2)  # the nearest
    if not user32.GetWindowRect(ctypes.c_void_p(window), ctypes.byref(beside)) \
            or not user32.GetMonitorInfoW(ctypes.c_void_p(screen), ctypes.byref(info)):
        return
    left, top, width, height = spot((beside.left, beside.top, beside.right, beside.bottom),
                                    (info.free.left, info.free.top, info.free.right, info.free.bottom))
    user32.SetWindowPos(ctypes.c_void_p(kernel32.GetConsoleWindow()), None, left, top, width, height, 0x0004)


def spot(window: tuple[int, int, int, int], free: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    """(left, top, width, height) of the pane, from the edges of the terminal and those of the screen."""
    left, top, right, bottom = window
    if right + WIDTH <= free[2]:
        x = right
    elif left - WIDTH >= free[0]:
        x = left - WIDTH
    else:
        x = free[2] - WIDTH
    top, bottom = max(top, free[1]), min(bottom, free[3])
    return x, top, WIDTH, max(bottom - top, 300)


def _give_focus_back(place: dict[str, object]) -> None:
    quiet = dict.fromkeys(("stdin", "stdout", "stderr"), subprocess.DEVNULL)
    with contextlib.suppress(OSError):
        if place["in"] == "tmux":
            subprocess.Popen(["tmux", "select-pane", "-t", str(place["back"])], **quiet)  # type: ignore[call-overload]
        elif place["in"] == "wt":
            subprocess.Popen([shutil.which("wt") or "wt", "-w", "0", "move-focus", "previous"],
                             **quiet)  # type: ignore[call-overload]
        elif place["in"] == "window" and sys.platform == "win32":
            import ctypes

            ctypes.WinDLL("user32").SetForegroundWindow(ctypes.c_void_p(int(str(place["back"]))))


# --- what a choice puts on the line -----------------------------------------------------------------------------


def texts(row: tree.Row, here: str, shell: str) -> tuple[str, str]:
    """What to put on an empty line, and in a line begun: a folder is somewhere to go, then a word like a file."""
    from .commands.go import cd_line
    from .commands.history import _word

    if not row.path.isprintable():
        raise StoreError(t("this name holds characters a terminal would obey"))
    path = row.path
    if tree.inside(path, here) and path != here:
        path = os.path.relpath(path, here)
        if path.startswith("-"):
            path = os.path.join(".", path)
    if os.name == "nt" and shell in ("bash", "zsh"):
        path = path.replace("\\", "/")
    plain = r"[\w./\\:-]+" if shell == "pwsh" else r"[\w./:-]+"  # elsewhere a backslash needs its quotes
    word = path if re.fullmatch(plain, path) else _word(path, shell)
    return (cd_line(row.path, shell) if row.folder else word), word


# --- the pane itself --------------------------------------------------------------------------------------------

_KEYS = {"\r": "enter", "\n": "enter", "\x1b": "escape", "\x03": "ctrl-c", "\x14": "ctrl-t",
         "A": "up", "B": "down", "C": "right", "D": "left", "H": "home", "F": "end",
         "1~": "home", "4~": "end", "5~": "page-up", "6~": "page-down"}
_WINDOWS = {"H": "up", "P": "down", "M": "right", "K": "left", "G": "home", "O": "end", "I": "page-up",
            "Q": "page-down"}


def decode(data: str) -> list[str]:
    """The names of the keys in what a POSIX terminal sent at once."""
    found = []
    for control, plain in re.findall(r"\x1b[\[O]([0-9;]*[A-Za-z~])|([\s\S])", data):
        found.append(_KEYS.get(control, "ignored") if control else _KEYS.get(plain, plain))
    return found


def _keys(fd: int) -> Callable[[float], list[str]]:
    """A function that waits this many seconds at most and gives the keys pressed."""
    if sys.platform == "win32":
        import msvcrt

        def read(seconds: float) -> list[str]:
            end = time.monotonic() + seconds
            while not msvcrt.kbhit():
                if time.monotonic() > end:
                    return []
                time.sleep(0.02)
            char = msvcrt.getwch()
            return [_WINDOWS.get(msvcrt.getwch(), "ignored") if char in "\x00\xe0" else _KEYS.get(char, char)]
    else:
        import select

        def read(seconds: float) -> list[str]:
            if not select.select([fd], [], [], seconds)[0]:
                return []
            data = os.read(fd, 1024)
            return decode(data.decode("utf-8", "replace")) if data else ["q"]  # the terminal went away
    return read


class Watch:
    """Asks git in the background: in a large repo the answer takes longer than a key should wait."""

    def __init__(self) -> None:
        self.found: tree.Changes | None = None
        self.thread: threading.Thread | None = None
        self.next = 0.0

    def ask(self, repos: list[str]) -> None:
        if time.monotonic() < self.next or self.thread and self.thread.is_alive():
            return

        def work() -> None:
            start = time.monotonic()
            self.found = tree.read_changes(repos)
            self.next = time.monotonic() + max(EVERY, 5 * (time.monotonic() - start))

        self.thread = threading.Thread(target=work, daemon=True)
        self.thread.start()

    def take(self) -> tree.Changes | None:
        found, self.found = self.found, None
        return found


def run_pane(folder: str) -> int:
    """The pane opened by `open_beside`."""
    link = Link(Path(folder))
    try:
        given = json.loads(link.read("pane.json"))
        start, shell, owner, place = given["folder"], given["shell"], int(given["owner"]), given["place"]
    except (ValueError, KeyError, TypeError):
        return 0  # closed before it was up
    if given.get("lang"):
        os.environ["HUB_LANG"] = given["lang"]
    os.environ.pop("MSYSTEM", None)  # the pane is a console of its own, not the terminal of Git Bash
    link.write("pid", str(os.getpid()))
    if place["in"] == "window":
        _go_beside(int(place["back"]))

    def choose(row: tree.Row, here: str) -> str:
        link.write("wanted", "\n".join(texts(row, here, shell)) + "\n")
        _give_focus_back(place)
        return ""

    try:
        return _show(start, choose, link, owner)
    finally:
        link.remove()


def run_here(folder: str, shell: str) -> int:
    """The tree in this terminal, tied to no shell: what is chosen goes to the clipboard."""

    def choose(row: tree.Row, here: str) -> str:
        text = texts(row, here, shell)[0]
        return t("copied: {text}", text=text) if clipboard.copy(text) else t("no clipboard here: {text}", text=text)

    return _show(folder, choose)


def _show(start: str, choose: Callable[[tree.Row, str], str], link: Link | None = None, owner: int = 0) -> int:
    if os.environ.get("HUB_NO_TTY"):
        raise StoreError(t("HUB_NO_TTY is set"))
    try:
        _, write, close, fd = picker._windows_session() if sys.platform == "win32" else picker._posix_session()
    except picker.Unavailable as exc:
        raise StoreError(t("the tree cannot be drawn in this terminal: {exc}", exc=exc)) from exc
    read, watch = _keys(fd), Watch()
    shown, drawn, at, message, looked = tree.Tree(start), None, "", "", time.monotonic()
    try:
        write("\x1b[?1049h\x1b[?25l")  # a screen of our own, without a cursor
        while True:
            if link:
                if not link.folder.is_dir():
                    return 0
                now = link.read("at").strip("\r\n")
                if now != at and os.path.isdir(now):
                    at = now
                    if at != shown.here:
                        shown.show(at)
                        watch.next = 0.0
            if time.monotonic() - looked > EVERY:
                if owner and not alive(owner):
                    return 0
                shown.refresh()
                looked = time.monotonic()
            watch.ask(shown.repos())
            if (changes := watch.take()) is not None:
                shown.take(changes)
            # The shell takes it by itself on an empty line. While it has not, say how to get it.
            waits = link is not None and (link.folder / "wanted").exists()
            size = os.get_terminal_size(fd)
            lines = tree.frame(shown, size.columns, size.lines,
                               t("Ctrl+T in the terminal puts it\non the line") if waits else message)
            if lines != drawn:
                write("\x1b[H" + "\r\n".join(f"{line}\x1b[K" for line in lines) + "\x1b[J")
                drawn = lines
            for key in read(0.15):
                message, repos = "", shown.repos()
                outcome = shown.key(key, max(1, size.lines - 4))
                if outcome == "close":
                    return 0
                if outcome == "choose":
                    try:
                        message = choose(shown.current(), shown.here)
                    except (StoreError, OSError) as exc:
                        message = str(exc)
                elif shown.repos() != repos:
                    watch.next = 0.0
    except KeyboardInterrupt:
        return 0
    finally:
        with contextlib.suppress(OSError):  # the window may be gone already
            write("\x1b[?25h\x1b[?1049l")
            close()
