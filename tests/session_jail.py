"""For the tests: a terminal in a job that kills every program it started when it ends, and lets none break away."""

import ctypes
import sys
from ctypes import wintypes

from session_terminal import Terminal

from shell_hub.sessions.conpty import check, kernel32

KILL_ON_JOB_CLOSE = 0x2000
EXTENDED_LIMITS = 9

kernel32.CreateJobObjectW.restype = wintypes.HANDLE
kernel32.GetCurrentProcess.restype = wintypes.HANDLE
kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
kernel32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]

job = kernel32.CreateJobObjectW(None, None)
limits = (ctypes.c_uint32 * 36)()  # JOBOBJECT_EXTENDED_LIMIT_INFORMATION, 144 bytes in 64-bit Windows
limits[4] = KILL_ON_JOB_CLOSE  # LimitFlags, after two 64-bit times
check(kernel32.SetInformationJobObject(job, EXTENDED_LIMITS, limits, ctypes.sizeof(limits)))
check(kernel32.AssignProcessToJobObject(job, kernel32.GetCurrentProcess()))

terminal = Terminal(sys.argv[1:])
terminal.wait_for("PS ", 60)
print("PS is there", flush=True)
sys.stdin.read()
