"""What a session asks of Windows: who may reach it, who started whom, and a process out of reach of its window."""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
from ctypes import wintypes
from pathlib import Path

if sys.platform != "win32":
    raise ImportError("sessions are for Windows")

from .conpty import check, kernel32

advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
user32 = ctypes.WinDLL("user32", use_last_error=True)

TOKEN_QUERY = 0x0008
TOKEN_USER = 1
SM_SHUTTINGDOWN = 0x2000
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
ERROR_ALREADY_EXISTS = 183
INVALID_HANDLE = wintypes.HANDLE(-1).value


class SECURITY_ATTRIBUTES(ctypes.Structure):
    _fields_ = [("nLength", wintypes.DWORD), ("lpSecurityDescriptor", ctypes.c_void_p), ("bInheritHandle", wintypes.BOOL)]


class PROCESSENTRY32(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_void_p),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", wintypes.LONG),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", wintypes.WCHAR * 260),
    ]


kernel32.GetCurrentProcess.restype = wintypes.HANDLE
kernel32.LocalFree.argtypes = [ctypes.c_void_p]
kernel32.IsProcessInJob.argtypes = [wintypes.HANDLE, wintypes.HANDLE, ctypes.POINTER(wintypes.BOOL)]
kernel32.CreateDirectoryW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(SECURITY_ATTRIBUTES)]
kernel32.CreateMutexW.argtypes = [ctypes.POINTER(SECURITY_ATTRIBUTES), wintypes.BOOL, wintypes.LPCWSTR]
kernel32.CreateMutexW.restype = wintypes.HANDLE
kernel32.CreateNamedPipeW.argtypes = [
    wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
    ctypes.POINTER(SECURITY_ATTRIBUTES),
]
kernel32.CreateNamedPipeW.restype = wintypes.HANDLE
kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.GetProcessTimes.argtypes = [wintypes.HANDLE, *[ctypes.POINTER(wintypes.FILETIME)] * 4]
kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32)]
kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32)]
advapi32.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
advapi32.GetTokenInformation.argtypes = [
    wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
]
advapi32.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [
    wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p,
]


# --- Who may reach a session -----------------------------------------------------------------------------------


def _user() -> str:
    """The identifier (SID) of the person this process runs for."""
    token = wintypes.HANDLE()
    check(advapi32.OpenProcessToken(kernel32.GetCurrentProcess(), TOKEN_QUERY, ctypes.byref(token)))
    try:
        size = wintypes.DWORD()
        advapi32.GetTokenInformation(token, TOKEN_USER, None, 0, ctypes.byref(size))
        held = ctypes.create_string_buffer(size.value)
        check(advapi32.GetTokenInformation(token, TOKEN_USER, held, size, ctypes.byref(size)))
    finally:
        kernel32.CloseHandle(token)
    text = ctypes.c_void_p()
    # TOKEN_USER starts with a pointer to the SID.
    check(advapi32.ConvertSidToStringSidW(ctypes.c_void_p.from_buffer(held), ctypes.byref(text)))
    try:
        return ctypes.wstring_at(text.value or 0)
    finally:
        kernel32.LocalFree(text)


def is_admin() -> bool:
    """Does this process hold the rights of an administrator now, and not only the possibility to ask for them?"""
    return bool(ctypes.windll.shell32.IsUserAnAdmin())


def _only_me(rules: str) -> SECURITY_ATTRIBUTES:
    descriptor = ctypes.c_void_p()  # never freed: one or two per process
    check(advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW(
        rules, 1, ctypes.byref(descriptor), None))
    return SECURITY_ATTRIBUTES(ctypes.sizeof(SECURITY_ATTRIBUTES), descriptor, False)


def private_pipe() -> SECURITY_ATTRIBUTES:
    """For a pipe: this user and the system. When run as administrator, no process without these rights either: the
    same user could otherwise type in an administrator's shell from an ordinary program."""
    label = "S:(ML;;NWNR;;;HI)" if is_admin() else ""
    return _only_me(f"D:P(A;;GA;;;{_user()})(A;;GA;;;SY){label}")


def private_folder(path: Path) -> None:
    """Make a folder where only this user, the administrators and the system can go."""
    if path.is_dir():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    rules = _only_me(f"D:P(A;OICI;FA;;;{_user()})(A;OICI;FA;;;BA)(A;OICI;FA;;;SY)")
    if not kernel32.CreateDirectoryW(str(path), ctypes.byref(rules)) and not path.is_dir():
        raise ctypes.WinError(ctypes.get_last_error())


def take_name(name: str) -> int | None:
    """Reserve a name on this computer until this process ends, or None if another has it."""
    handle = kernel32.CreateMutexW(None, False, name)
    if handle and ctypes.get_last_error() != ERROR_ALREADY_EXISTS:
        return handle
    if handle:
        kernel32.CloseHandle(handle)
    return None


# --- Processes -------------------------------------------------------------------------------------------------


def _born(pid: int) -> int | None:
    """When a process started, in a unit of Windows; None when it is gone or not ours to look at."""
    process = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not process:
        return None
    times = [wintypes.FILETIME() for _ in range(4)]
    known = kernel32.GetProcessTimes(process, *(ctypes.byref(time) for time in times))
    kernel32.CloseHandle(process)
    return times[0].dwHighDateTime << 32 | times[0].dwLowDateTime if known else None


def ancestors(of: int | None = None) -> list[tuple[int, str]]:
    """(pid, program) of what started a process, this one by default, what started that, and so on."""
    snapshot = kernel32.CreateToolhelp32Snapshot(0x2, 0)  # processes
    if snapshot == INVALID_HANDLE:
        return []
    entry = PROCESSENTRY32(dwSize=ctypes.sizeof(PROCESSENTRY32))
    running = {}
    more = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
    while more:
        running[entry.th32ProcessID] = (entry.th32ParentProcessID, entry.szExeFile.lower())
        more = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
    kernel32.CloseHandle(snapshot)
    found: list[tuple[int, str]] = []
    of = os.getpid() if of is None else of
    pid = running.get(of, (0, ""))[0]
    child_born = _born(of)
    while pid in running:
        born = _born(pid)
        if born is None or child_born is None or born > child_born:
            break  # the real parent is gone, and Windows gave its number to another
        parent, program = running[pid]
        found.append((pid, program))
        pid, child_born = parent, born
    return found


def windows_is_stopping() -> bool:
    """Is this Windows session ending: a sign-out, a restart, a shutdown?"""
    return bool(user32.GetSystemMetrics(SM_SHUTTINGDOWN))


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


def _start_free(command: list[str], environment: dict[str, str], cwd: Path) -> subprocess.Popen[bytes] | None:
    """Start a process that belongs to no job, or nothing at all."""
    try:
        process = subprocess.Popen(
            command, env=environment, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_BREAKAWAY_FROM_JOB)
    except PermissionError:
        return None
    # Jobs nest. Leaving the inner one succeeds, and says nothing of an outer one that still holds the process.
    held = wintypes.BOOL()
    check(kernel32.IsProcessInJob(int(process._handle), None, ctypes.byref(held)))  # type: ignore[attr-defined, unused-ignore]
    if held:
        process.kill()
        process.wait()
        return None
    return process


def start_out_of_reach(command: list[str], environment: dict[str, str], cwd: Path) -> subprocess.Popen[bytes] | None:
    """Start a process that does not end with our window. The process, or None when WMI started it."""
    process = _start_free(command, environment, cwd)
    if not process:
        # The window keeps its programs in a job that ends with it, and lets none out.
        subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", START_BY_WMI], cwd=cwd, check=True,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env={**environment, "HUB_START": subprocess.list2cmdline(command)})
    return process
