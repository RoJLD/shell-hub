"""The pipe between a session and its windows. One message is one letter, then its content."""

from __future__ import annotations

import ctypes
import secrets
import sys
from multiprocessing import AuthenticationError
from multiprocessing.connection import answer_challenge, deliver_challenge

if sys.platform != "win32":
    raise ImportError("sessions are for Windows")

import _winapi

# Python has these on Windows alone.
from multiprocessing.connection import PipeClient, PipeConnection  # type: ignore[attr-defined, unused-ignore]

from ..errors import StoreError
from ..messages import t
from .places import State
from .system import INVALID_HANDLE, kernel32, private_pipe

# From a window, or from a command
ATTACH, INPUT, SIZE, INFO, KILL, DETACH, RENAME = b"a", b"i", b"s", b"?", b"k", b"d", b"n"
LOT = b"b"  # then the item of the Brain the session is for, or nothing
# From `hub mcp`: what was drawn since a point, and what an agent types. Neither takes the session from its window.
READ, TYPE = b"r", b"y"
# From the session. The last three are the last word it says to a window.
OUTPUT, NAMED, ENDED, TAKEN, LEFT = b"o", b"n", b"e", b"t", b"l"

DUPLEX, OVERLAPPED, FIRST = 0x3, 0x40000000, 0x00080000
MESSAGES, REJECT_REMOTE = 0x4 | 0x2, 0x8
ERROR_NO_DATA = 232


class Door:
    """The pipe a session listens on. Python's own Listener lets other users and other computers knock."""

    def __init__(self) -> None:
        self.address = rf"\\.\pipe\shell-hub-{secrets.token_hex(16)}"
        self._rules = private_pipe()
        self._next = self._make(FIRST)

    def _make(self, first: int = 0) -> int:
        handle = kernel32.CreateNamedPipeW(
            self.address, DUPLEX | OVERLAPPED | first, MESSAGES | REJECT_REMOTE, 255, 8192, 8192, 0,
            ctypes.byref(self._rules))
        if handle == INVALID_HANDLE:
            raise ctypes.WinError(ctypes.get_last_error())
        return handle

    def accept(self) -> PipeConnection:
        """Wait for the next one who knocks. Nothing is known of them yet."""
        # The next place is made first: a pipe without a free place looks like a session that is gone.
        handle, self._next = self._next, self._make()
        try:
            waiting = _winapi.ConnectNamedPipe(handle, overlapped=True)
            _winapi.WaitForMultipleObjects([waiting.event], False, _winapi.INFINITE)
            _, error = waiting.GetOverlappedResult(True)
            if error:
                raise ctypes.WinError(error)
        except OSError as exc:
            if exc.winerror != ERROR_NO_DATA:  # knocked and left: reading will tell
                _winapi.CloseHandle(handle)
                raise
        return PipeConnection(handle)


def welcome(connection: PipeConnection, key: bytes) -> None:
    """Each side proves to the other that it knows the key, without saying it."""
    deliver_challenge(connection, key)
    answer_challenge(connection, key)


def connect(state: State) -> PipeConnection | None:
    """The session, or None when it no longer runs."""
    try:
        connection = PipeClient(state.address)
    except FileNotFoundError:
        return None
    except PermissionError as exc:
        raise StoreError(t("this session was opened as administrator: reach it from an administrator window")) from exc
    try:
        if not connection.poll(10):
            raise StoreError(t("this session does not answer (process {pid})", pid=state.holder))
        key = bytes.fromhex(state.key)
        answer_challenge(connection, key)
        deliver_challenge(connection, key)
        return connection
    except (EOFError, ConnectionError):
        connection.close()
        return None  # it ended meanwhile
    except AuthenticationError as exc:
        connection.close()
        raise StoreError(t("something else answers in place of this session")) from exc
    except BaseException:
        connection.close()
        raise

