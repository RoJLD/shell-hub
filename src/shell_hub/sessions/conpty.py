"""A program in a Windows pseudoconsole (ConPTY), with the standard library alone."""

from __future__ import annotations

import ctypes
import subprocess
import sys
import threading
from ctypes import wintypes

if sys.platform != "win32":
    raise ImportError("a pseudoconsole is a thing of Windows")

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

EXTENDED_STARTUPINFO_PRESENT = 0x00080000
CREATE_UNICODE_ENVIRONMENT = 0x00000400
STARTF_USESTDHANDLES = 0x00000100
PROC_THREAD_ATTRIBUTE_PSEUDOCONSOLE = 0x00020016
INFINITE = 0xFFFFFFFF
CHUNK = 32 * 1024


class COORD(ctypes.Structure):
    _fields_ = [("X", wintypes.SHORT), ("Y", wintypes.SHORT)]


class STARTUPINFO(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("lpReserved", wintypes.LPWSTR),
        ("lpDesktop", wintypes.LPWSTR),
        ("lpTitle", wintypes.LPWSTR),
        ("dwX", wintypes.DWORD),
        ("dwY", wintypes.DWORD),
        ("dwXSize", wintypes.DWORD),
        ("dwYSize", wintypes.DWORD),
        ("dwXCountChars", wintypes.DWORD),
        ("dwYCountChars", wintypes.DWORD),
        ("dwFillAttribute", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("wShowWindow", wintypes.WORD),
        ("cbReserved2", wintypes.WORD),
        ("lpReserved2", ctypes.c_void_p),
        ("hStdInput", wintypes.HANDLE),
        ("hStdOutput", wintypes.HANDLE),
        ("hStdError", wintypes.HANDLE),
    ]


class STARTUPINFOEX(ctypes.Structure):
    _fields_ = [("StartupInfo", STARTUPINFO), ("lpAttributeList", ctypes.c_void_p)]


class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("hProcess", wintypes.HANDLE),
        ("hThread", wintypes.HANDLE),
        ("dwProcessId", wintypes.DWORD),
        ("dwThreadId", wintypes.DWORD),
    ]


PHANDLE = ctypes.POINTER(wintypes.HANDLE)
LPDWORD = ctypes.POINTER(wintypes.DWORD)
kernel32.CreatePipe.argtypes = [PHANDLE, PHANDLE, ctypes.c_void_p, wintypes.DWORD]
kernel32.CreatePseudoConsole.argtypes = [COORD, wintypes.HANDLE, wintypes.HANDLE, wintypes.DWORD, PHANDLE]
kernel32.CreatePseudoConsole.restype = ctypes.HRESULT
kernel32.ResizePseudoConsole.argtypes = [wintypes.HANDLE, COORD]
kernel32.ResizePseudoConsole.restype = ctypes.HRESULT
kernel32.ClosePseudoConsole.argtypes = [wintypes.HANDLE]
kernel32.ClosePseudoConsole.restype = None
kernel32.InitializeProcThreadAttributeList.argtypes = [
    ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(ctypes.c_size_t),
]
kernel32.UpdateProcThreadAttribute.argtypes = [
    ctypes.c_void_p, wintypes.DWORD, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p,
    ctypes.c_void_p,
]
kernel32.DeleteProcThreadAttributeList.argtypes = [ctypes.c_void_p]
kernel32.CreateProcessW.argtypes = [
    wintypes.LPCWSTR, wintypes.LPWSTR, ctypes.c_void_p, ctypes.c_void_p, wintypes.BOOL, wintypes.DWORD,
    ctypes.c_void_p, wintypes.LPCWSTR, ctypes.POINTER(STARTUPINFOEX), ctypes.POINTER(PROCESS_INFORMATION),
]
kernel32.ReadFile.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, LPDWORD, ctypes.c_void_p]
kernel32.WriteFile.argtypes = [wintypes.HANDLE, ctypes.c_char_p, wintypes.DWORD, LPDWORD, ctypes.c_void_p]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, LPDWORD]
kernel32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]


def check(ok: int) -> None:
    if not ok:
        raise ctypes.WinError(ctypes.get_last_error())


def _pipe() -> tuple[wintypes.HANDLE, wintypes.HANDLE]:
    read, write = wintypes.HANDLE(), wintypes.HANDLE()
    check(kernel32.CreatePipe(ctypes.byref(read), ctypes.byref(write), None, 0))
    return read, write


class PseudoConsole:
    """`argv` running in a console without a window. It lives as long as the process that holds this object."""

    def __init__(self, argv: list[str], cols: int, rows: int, cwd: str | None = None):
        console_in, self._input = _pipe()
        self._output, console_out = _pipe()
        self._console = wintypes.HANDLE()
        self._lock = threading.Lock()
        kernel32.CreatePseudoConsole(COORD(cols, rows), console_in, console_out, 0, ctypes.byref(self._console))
        # The pseudoconsole has its own copies. Ours must go, or the output never ends.
        kernel32.CloseHandle(console_in)
        kernel32.CloseHandle(console_out)
        self._start(argv, cwd)

    def _start(self, argv: list[str], cwd: str | None) -> None:
        size = ctypes.c_size_t()
        kernel32.InitializeProcThreadAttributeList(None, 1, 0, ctypes.byref(size))
        attributes = ctypes.create_string_buffer(size.value)
        check(kernel32.InitializeProcThreadAttributeList(attributes, 1, 0, ctypes.byref(size)))
        check(kernel32.UpdateProcThreadAttribute(
            attributes, 0, PROC_THREAD_ATTRIBUTE_PSEUDOCONSOLE, self._console, ctypes.sizeof(wintypes.HANDLE),
            None, None))
        startup = STARTUPINFOEX()
        startup.StartupInfo.cb = ctypes.sizeof(STARTUPINFOEX)
        # Null handles, said explicitly: otherwise the program gets the redirected ones of this process and
        # writes there instead of in the pseudoconsole.
        startup.StartupInfo.dwFlags = STARTF_USESTDHANDLES
        startup.lpAttributeList = ctypes.addressof(attributes)
        # "Ignore Ctrl+C" is inherited: a session started from a program that ignores it could never be interrupted.
        kernel32.SetConsoleCtrlHandler(None, False)
        process = PROCESS_INFORMATION()
        command = ctypes.create_unicode_buffer(subprocess.list2cmdline(argv))
        try:
            check(kernel32.CreateProcessW(
                None, command, None, None, False, EXTENDED_STARTUPINFO_PRESENT | CREATE_UNICODE_ENVIRONMENT, None,
                cwd, ctypes.byref(startup), ctypes.byref(process)))
        except OSError:
            self.close()
            raise
        finally:
            kernel32.DeleteProcThreadAttributeList(attributes)
        kernel32.CloseHandle(process.hThread)
        self._process = process.hProcess
        self.pid = process.dwProcessId

    def read(self) -> bytes:
        """What the console draws next; empty once it is closed."""
        buffer = ctypes.create_string_buffer(CHUNK)
        count = wintypes.DWORD()
        if not kernel32.ReadFile(self._output, buffer, CHUNK, ctypes.byref(count), None):
            return b""
        return buffer.raw[:count.value]

    def write(self, data: bytes) -> None:
        count = wintypes.DWORD()
        while data:
            check(kernel32.WriteFile(self._input, data, len(data), ctypes.byref(count), None))
            data = data[count.value:]

    def resize(self, cols: int, rows: int) -> None:
        with self._lock:
            if self._console:
                kernel32.ResizePseudoConsole(self._console, COORD(cols, rows))

    def wait(self) -> int:
        """The exit code of the program, once it ends."""
        kernel32.WaitForSingleObject(self._process, INFINITE)
        code = wintypes.DWORD()
        check(kernel32.GetExitCodeProcess(self._process, ctypes.byref(code)))
        return code.value

    def ended(self, seconds: float) -> bool:
        """Wait this long for the program to end; did it?"""
        return kernel32.WaitForSingleObject(self._process, int(seconds * 1000)) == 0

    def terminate(self) -> None:
        kernel32.TerminateProcess(self._process, 1)

    def close(self) -> None:
        """Close the console, as closing a window does. Before Windows 11 24H2 this waits until `read` has drained
        the output, so another thread must be reading."""
        with self._lock:
            console, self._console = self._console, wintypes.HANDLE()
            if console:
                kernel32.ClosePseudoConsole(console)
