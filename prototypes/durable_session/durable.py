"""A shell session that outlives its window, on Windows. Prototype of gate G2: see notes/durable-session-prototype.md.

    python durable.py open work          open the session "work", starting it if needed
    python durable.py list               the sessions that are running
    python durable.py close work         end one

F12 leaves the window and keeps the session, and so does closing the window.
"""

from __future__ import annotations

import argparse
import codecs
import ctypes
import json
import os
import queue
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from ctypes import wintypes
from multiprocessing import AuthenticationError
from multiprocessing.connection import Client, Connection, Listener, answer_challenge, deliver_challenge
from pathlib import Path
from typing import TypeVar

from conpty import CHUNK, PseudoConsole, check, kernel32
from replay import Answering, Replay

T = TypeVar("T")

# One message is one letter, then its content.
ATTACH, INPUT, SIZE, INFO, KILL = b"a", b"i", b"s", b"?", b"k"  # from a window
OUTPUT, ENDED, TAKEN = b"o", b"e", b"t"  # from the session


def sessions_dir() -> Path:
    """Not in ~/.hub, which `hub sync` can publish: these files hold the key of each session."""
    return Path(os.environ.get("HUB_SESSIONS") or Path(os.environ["LOCALAPPDATA"], "shell-hub", "sessions"))


def state_file(name: str) -> Path:
    if not re.fullmatch(r"[\w-]{1,64}", name):
        raise SystemExit(f"{name!r}: a session name holds letters, digits, - and _ only")
    return sessions_dir() / f"{name}.json"


def patiently(action: Callable[[], T]) -> T:
    """Do it, again for a while if refused: another program, an antivirus say, may be reading a file just written."""
    deadline = time.monotonic() + 3
    while True:
        try:
            return action()
        except PermissionError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.05)


# --- The session: one process without a window, which holds the pseudoconsole ---------------------------------


class Window:
    """One attached window, seen from the session."""

    def __init__(self, connection: Connection):
        self.connection = connection
        self.gone = False
        self._queue: queue.Queue[bytes] = queue.Queue(maxsize=64)
        threading.Thread(target=self._send, daemon=True).start()

    def put(self, message: bytes) -> None:
        """Wait for a slow window, as any terminal does, but never for one that is gone."""
        while not self.gone:
            try:
                return self._queue.put(message, timeout=0.2)
            except queue.Full:
                continue

    def _send(self) -> None:
        try:
            while True:
                message = self._queue.get()
                self.connection.send_bytes(message)
                if message[:1] in (ENDED, TAKEN):
                    return
        except OSError:
            self.gone = True


class Session:
    def __init__(self, argv: list[str], cols: int, rows: int):
        self.console = PseudoConsole(argv, cols, rows)
        self.replay = Replay()
        self.answering = Answering()
        self.window: Window | None = None
        self.lock = threading.Lock()
        self.drained = threading.Event()
        threading.Thread(target=self._pump, daemon=True).start()

    def _pump(self) -> None:
        while data := self.console.read():
            with self.lock:
                self.replay.add(data)
                window = self.window
            if window:
                window.put(OUTPUT + data)
            elif answers := self.answering.answers(data):
                self.console.write(answers)
        self.drained.set()

    def attach(self, connection: Connection) -> Window:
        """Give the session to this window; the one that had it is told so."""
        window = Window(connection)
        with self.lock:
            before, self.window = self.window, window
            replay = self.replay.bytes()
            for start in range(0, len(replay), CHUNK):
                window.put(OUTPUT + replay[start:start + CHUNK])
        if before:
            before.gone = True  # frees the pump if it was waiting for that window
            try:
                before._queue.put_nowait(TAKEN)
            except queue.Full:
                before.connection.close()
        return window

    def leave(self, window: Window) -> None:
        window.gone = True
        with self.lock:
            if self.window is window:
                self.window = None

    def serve(self, connection: Connection, key: bytes) -> None:
        """Answer one connection, in its own thread, so that a silent one blocks nobody."""
        window = None
        try:
            deliver_challenge(connection, key)
            answer_challenge(connection, key)
            while True:
                message = connection.recv_bytes()
                kind, content = message[:1], message[1:]
                if kind == ATTACH:
                    window = self.attach(connection)
                elif kind == INPUT:
                    self.console.write(content)
                elif kind == SIZE:
                    cols, rows = json.loads(content)
                    self.console.resize(cols, rows)
                elif kind == INFO:
                    connection.send_bytes(json.dumps({"attached": self.window is not None}).encode())
                elif kind == KILL:
                    self.console.terminate()
        except (OSError, EOFError, AuthenticationError):
            pass
        finally:
            if window:
                self.leave(window)
            connection.close()

    def wait(self) -> int:
        """The exit code of the shell, once it has ended and all it drew is sent."""
        code = self.console.wait()
        self.console.close()
        self.drained.wait(5)
        return code

    def say_ended(self, code: int) -> None:
        with self.lock:
            window = self.window
        if window:
            window.put(ENDED + str(code).encode())
            time.sleep(0.5)  # let the message leave before the process does


def run_session(name: str, cols: int, rows: int, argv: list[str]) -> None:
    key = secrets.token_bytes(32)
    session = Session(argv, cols, rows)
    listener = Listener(rf"\\.\pipe\shell-hub-{secrets.token_hex(16)}", "AF_PIPE")

    def accept() -> None:
        while True:
            try:
                connection = listener.accept()
            except OSError:
                continue
            threading.Thread(target=session.serve, args=(connection, key), daemon=True).start()

    threading.Thread(target=accept, daemon=True).start()
    path = state_file(name)
    draft = path.with_suffix(f".{os.getpid()}.tmp")
    draft.write_text(json.dumps({
        "address": listener.address, "key": key.hex(), "holder": os.getpid(), "shell": session.console.pid,
        "command": argv, "started": time.time(),
    }))
    try:
        patiently(lambda: draft.rename(path))  # fails if the name was taken meanwhile
        code = session.wait()
        patiently(path.unlink)  # before the window hears of it, so that no one finds an ended session
        session.say_ended(code)
    finally:
        draft.unlink(missing_ok=True)


# --- Starting it out of reach of the window --------------------------------------------------------------------

# WMI starts the process itself, so it belongs to no job of ours. It would not have our environment: pass it.
START_BY_WMI = """
$startup = New-CimInstance -ClientOnly -Namespace root/cimv2 -ClassName Win32_ProcessStartup -Property @{
  ShowWindow = [uint16]0; CreateFlags = [uint32]16
  EnvironmentVariables = [string[]](Get-ChildItem env: | ForEach-Object { "$($_.Name)=$($_.Value)" })
}
$made = Invoke-CimMethod -Namespace root/cimv2 -ClassName Win32_Process -MethodName Create -Arguments @{
  CommandLine = $env:HUB_START; CurrentDirectory = (Get-Location).ProviderPath; ProcessStartupInformation = $startup
}
exit $made.ReturnValue
"""


kernel32.IsProcessInJob.argtypes = [wintypes.HANDLE, wintypes.HANDLE, ctypes.POINTER(wintypes.BOOL)]


def start_free(command: list[str], environment: dict[str, str]) -> subprocess.Popen[bytes] | None:
    """Start a process that belongs to no job, or nothing at all."""
    try:
        process = subprocess.Popen(
            command, env=environment, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_BREAKAWAY_FROM_JOB)
    except PermissionError:
        return None
    # Jobs nest. Leaving the inner one succeeds, and says nothing of an outer one that still holds the process.
    held = wintypes.BOOL()
    check(kernel32.IsProcessInJob(int(process._handle), None, ctypes.byref(held)))  # type: ignore[attr-defined]
    if held:
        process.kill()
        process.wait()
        return None
    return process


def start(name: str, argv: list[str]) -> None:
    sessions_dir().mkdir(parents=True, exist_ok=True)
    cols, rows = shutil.get_terminal_size()
    # Not the python.exe of a virtual environment: it only starts the real one, in a job of its own.
    python = getattr(sys, "_base_executable", sys.executable)
    command = [python, str(Path(__file__).resolve()), "hold", name, str(cols), str(rows), *argv]
    log = sessions_dir() / f"{name}.log"
    environment = {**os.environ, "HUB_LOG": str(log)}
    process = start_free(command, environment)
    if not process:
        # The window keeps its programs in a job that ends with it, and lets none out.
        subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", START_BY_WMI],
            env={**environment, "HUB_START": subprocess.list2cmdline(command)}, check=True)
    deadline = time.monotonic() + 20
    while not state_file(name).exists():
        if time.monotonic() > deadline or (process and process.poll() is not None):
            raise SystemExit(f"the session did not start: see {log}")
        time.sleep(0.05)


# --- The window ------------------------------------------------------------------------------------------------

kernel32.CreateFileW.argtypes = [
    wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD,
    wintypes.HANDLE,
]
kernel32.CreateFileW.restype = wintypes.HANDLE
kernel32.GetConsoleMode.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
kernel32.SetConsoleMode.argtypes = [wintypes.HANDLE, wintypes.DWORD]
CONSOLE_IO = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
kernel32.ReadConsoleW.argtypes = CONSOLE_IO
kernel32.WriteConsoleW.argtypes = CONSOLE_IO

INPUT_AS_SEQUENCES = 0x0200  # and nothing else: no line editing, no echo, Ctrl+C is a key
OUTPUT_AS_SEQUENCES = 0x0001 | 0x0004 | 0x0008  # processed, sequences, no automatic carriage return
LEAVE = b"\x1b[24~"  # F12
# A key event in full: key; scan code; character; 1 when pressed; modifiers; repeats.
KEY_EVENT = re.compile(rb"\x1b\[(\d*);\d*;(\d*);(\d*);\d*;\d*_")
# Undo what the session asked of the window: alternate screen, mouse, focus, paste, key events, hidden cursor, colour.
RESET = "\x1b[?1049l\x1b[?1000l\x1b[?1002l\x1b[?1003l\x1b[?1006l\x1b[?1004l\x1b[?2004l\x1b[?9001l\x1b[?25h\x1b[m\r\n"


def plain(typed: bytes) -> bytes:
    """The keys as plain sequences. A console may ask its window for key events in full; it then gives F12 as one
    event, or as four, one per character of its plain sequence, when the window does not know full events."""

    def spell(event: re.Match[bytes]) -> bytes:
        key, character, pressed = (int(part or 0) for part in event.groups())
        if not pressed:
            return b""
        return LEAVE if key == 123 else chr(character).encode("utf-8", "replace") if character else b""

    return KEY_EVENT.sub(spell, typed)


class Console:
    """The console of this window, read and written as sequences."""

    def __init__(self) -> None:
        self._in, self._out = self._open("CONIN$"), self._open("CONOUT$")
        self._modes = [(handle, self._mode(handle)) for handle in (self._in, self._out)]
        check(kernel32.SetConsoleMode(self._in, INPUT_AS_SEQUENCES))
        check(kernel32.SetConsoleMode(self._out, OUTPUT_AS_SEQUENCES))
        self._typed = codecs.getincrementaldecoder("utf-16-le")("replace")
        self._drawn = codecs.getincrementaldecoder("utf-8")("replace")

    @staticmethod
    def _open(name: str) -> int:
        handle = kernel32.CreateFileW(name, 0xC0000000, 3, None, 3, 0, None)
        if handle == wintypes.HANDLE(-1).value:
            raise SystemExit("open a session from a terminal window")
        return handle

    @staticmethod
    def _mode(handle: int) -> int:
        mode = wintypes.DWORD()
        check(kernel32.GetConsoleMode(handle, ctypes.byref(mode)))
        return mode.value

    def read(self) -> bytes:
        buffer = ctypes.create_string_buffer(8192)
        count = wintypes.DWORD()
        check(kernel32.ReadConsoleW(self._in, buffer, 4096, ctypes.byref(count), None))
        return self._typed.decode(buffer.raw[:2 * count.value]).encode("utf-8", "replace")

    def write(self, text: str) -> None:
        data = text.encode("utf-16-le", "replace")
        check(kernel32.WriteConsoleW(self._out, data, len(data) // 2, ctypes.byref(wintypes.DWORD()), None))

    def draw(self, data: bytes) -> None:
        if text := self._drawn.decode(data):
            self.write(text)

    def restore(self) -> None:
        self.write(RESET)
        for handle, mode in self._modes:
            kernel32.SetConsoleMode(handle, mode)


def connect(name: str) -> Connection | None:
    """The session of this name, or None. A file left by a session that died without a word is removed."""
    path = state_file(name)
    try:
        state = json.loads(patiently(path.read_text))
        return Client(state["address"], "AF_PIPE", authkey=bytes.fromhex(state["key"]))
    except FileNotFoundError:
        path.unlink(missing_ok=True)
        return None


def attach(connection: Connection, name: str) -> int:
    console = Console()
    sending = threading.Lock()
    said: list[str] = []

    def send(message: bytes) -> None:
        with sending:
            connection.send_bytes(message)

    def keys() -> None:
        last = b""
        while True:
            typed = console.read()
            last = (last + typed)[-256:]  # a key can come in several reads
            if LEAVE in plain(last):
                said.append(f"[{name} goes on. Reopen it: python durable.py open {name}]")
                connection.close()
                return
            send(INPUT + typed)

    def follow_size(size: os.terminal_size) -> None:
        while True:
            time.sleep(0.2)
            if (now := shutil.get_terminal_size()) != size:
                size = now
                send(SIZE + json.dumps(size).encode())

    code = 0
    size = shutil.get_terminal_size()
    try:
        send(ATTACH)
        send(SIZE + json.dumps(size).encode())
        threading.Thread(target=keys, daemon=True).start()
        threading.Thread(target=follow_size, args=(size,), daemon=True).start()
        while True:
            message = connection.recv_bytes()
            if message[:1] == OUTPUT:
                console.draw(message[1:])
            elif message[:1] == ENDED:
                code = int(message[1:])
                said.append(f"[{name} ended, exit code {code}]")
                break
            elif message[:1] == TAKEN:
                said.append(f"[{name} was opened in another window]")
                break
    except (OSError, EOFError):
        said.append(f"[{name} was lost: its process is gone]")
        code = 0 if len(said) > 1 else 1
    console.restore()
    console.write(said[0] + "\r\n")
    return code


# --- Commands --------------------------------------------------------------------------------------------------


def names() -> list[str]:
    return sorted(path.stem for path in sessions_dir().glob("*.json"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    opening = commands.add_parser("open")
    opening.add_argument("name")
    opening.add_argument("shell", nargs=argparse.REMAINDER, help="the shell to start; PowerShell by default")
    commands.add_parser("list")
    commands.add_parser("close").add_argument("name")
    holding = commands.add_parser("hold")  # the session itself, started by `open`
    holding.add_argument("name")
    holding.add_argument("cols", type=int)
    holding.add_argument("rows", type=int)
    holding.add_argument("shell", nargs=argparse.REMAINDER)
    args = parser.parse_args()

    if args.command == "hold":
        os.environ.pop("HUB_START", None)
        sys.stdout = sys.stderr = open(os.environ.pop("HUB_LOG"), "w", encoding="utf-8")
        run_session(args.name, args.cols, args.rows, args.shell)
        return 0
    if args.command == "list":
        for name in names():
            if connection := connect(name):
                connection.send_bytes(INFO)
                attached = json.loads(connection.recv_bytes())["attached"]
                state = json.loads(patiently(state_file(name).read_text))
                print(f"{name}\t{'open' if attached else 'waiting'}\t{subprocess.list2cmdline(state['command'])}")
        return 0
    connection = connect(args.name)
    if args.command == "close":
        if not connection:
            raise SystemExit(f"no session {args.name}")
        connection.send_bytes(KILL)
        while state_file(args.name).exists():
            time.sleep(0.05)
        return 0
    if not connection:
        start(args.name, args.shell or [shutil.which("pwsh") or "powershell", "-NoLogo"])
        connection = connect(args.name)
        if not connection:
            raise SystemExit(f"{args.name} ended as soon as it started")
    return attach(connection, args.name)


if __name__ == "__main__":
    sys.exit(main())
