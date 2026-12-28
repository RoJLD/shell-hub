"""The window of a session: what is typed goes to it, what it draws is shown."""

from __future__ import annotations

import codecs
import ctypes
import json
import os
import re
import sys
import threading
import time
from ctypes import wintypes

if sys.platform != "win32":
    raise ImportError("sessions are for Windows")

import msvcrt

from ..errors import StoreError
from ..messages import t
from .channel import ATTACH, ENDED, INPUT, LEFT, NAMED, OUTPUT, SIZE, TAKEN, PipeConnection
from .conpty import COORD, check, kernel32


class SCREEN(ctypes.Structure):
    """CONSOLE_SCREEN_BUFFER_INFO"""

    _fields_ = [("dwSize", COORD), ("dwCursorPosition", COORD), ("wAttributes", wintypes.WORD),
                ("srWindow", wintypes.SMALL_RECT), ("dwMaximumWindowSize", COORD)]


kernel32.GetConsoleScreenBufferInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(SCREEN)]
kernel32.GetConsoleMode.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
kernel32.SetConsoleMode.argtypes = [wintypes.HANDLE, wintypes.DWORD]
CONSOLE_IO: list = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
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
    """The console of this window, read and written as sequences between `open` and `restore`."""

    def __init__(self) -> None:
        try:
            self._files = [os.open("CONIN$", os.O_RDWR), os.open("CONOUT$", os.O_RDWR)]
        except OSError as exc:
            raise StoreError(t("open a session from a terminal window")) from exc
        self._in, self._out = (msvcrt.get_osfhandle(file) for file in self._files)
        self._modes = [(handle, self._mode(handle)) for handle in (self._in, self._out)]
        self._typed = codecs.getincrementaldecoder("utf-16-le")("replace")
        self._drawn = codecs.getincrementaldecoder("utf-8")("replace")

    @staticmethod
    def _mode(handle: int) -> int:
        mode = wintypes.DWORD()
        check(kernel32.GetConsoleMode(handle, ctypes.byref(mode)))
        return mode.value

    def size(self) -> os.terminal_size:
        # Not os.get_terminal_size: before Python 3.11 it only knows the three standard streams.
        seen = SCREEN()
        check(kernel32.GetConsoleScreenBufferInfo(self._out, ctypes.byref(seen)))
        shown = seen.srWindow
        return os.terminal_size((shown.Right - shown.Left + 1, shown.Bottom - shown.Top + 1))

    def open(self) -> None:
        check(kernel32.SetConsoleMode(self._in, INPUT_AS_SEQUENCES))
        check(kernel32.SetConsoleMode(self._out, OUTPUT_AS_SEQUENCES))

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


def goes_on(name: str) -> str:
    return t("[{name} goes on. To find it again: hub sessions open {name}]", name=name)


def attach(connection: PipeConnection, name: str, console: Console) -> int:
    """Show the session until it ends or the window leaves it. The exit code of the shell, 0 when it goes on."""
    sending = threading.Lock()
    left = threading.Event()

    def send(message: bytes) -> None:
        with sending:
            connection.send_bytes(message)

    def keys() -> None:
        last = b""
        try:
            while True:
                typed = console.read()
                last = (last + typed)[-256:]  # a key can come in several reads
                if LEAVE in plain(last):
                    left.set()
                    connection.close()
                    return
                send(INPUT + typed)
        except OSError:
            pass  # the session is gone, and the loop below says so

    def follow_size(size: os.terminal_size) -> None:
        try:
            while True:
                time.sleep(0.2)
                if (now := console.size()) != size:
                    size = now
                    send(SIZE + json.dumps(size).encode())
        except OSError:
            pass

    code = 0
    console.open()
    try:
        size = console.size()
        send(ATTACH)
        send(SIZE + json.dumps(size).encode())
        threading.Thread(target=keys, daemon=True).start()
        threading.Thread(target=follow_size, args=(size,), daemon=True).start()
        while True:
            message = connection.recv_bytes()
            kind, content = message[:1], message[1:]
            if kind == OUTPUT:
                console.draw(content)
            elif kind == NAMED:
                name = content.decode()
            elif kind == ENDED:
                code = int(content)
                said = t("[{name} ended, exit code {code}]", name=name, code=code)
                break
            elif kind == TAKEN:
                said = t("[{name} was opened in another window]", name=name)
                break
            elif kind == LEFT:
                said = goes_on(name)
                break
    except (OSError, EOFError, TypeError):  # TypeError: closed by F12 between two reads
        if left.is_set():
            said = goes_on(name)
        else:
            code = 1
            said = t("[{name} was lost: its process is gone. To start it again in its folder: "
                     "hub sessions open {name}]", name=name)
    finally:
        console.restore()
    console.write(said + "\r\n")
    return code
