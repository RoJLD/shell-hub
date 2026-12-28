"""What the session costs, against the same shell without it: the delay of a key, the speed of a long output.

    python measure.py
"""

from __future__ import annotations

import ctypes
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes
from pathlib import Path

from conpty import kernel32
from terminal import Terminal

SHELL = [
    os.environ.get("TEST_SHELL") or shutil.which("pwsh") or "powershell",
    "-NoLogo", "-NoProfile", "-NoExit", "-Command", "Set-PSReadLineOption -HistorySaveStyle SaveNothing",
]
DURABLE = [sys.executable, str(Path(__file__).with_name("durable.py"))]
KEYS = 200
LINES = 100_000
TIMES = 15


class Counting(Terminal):
    """Keeps the end of what is drawn instead of a screen: pyte is far slower than what is measured."""

    end = b""

    def _draw(self) -> None:
        while data := self.console.read():
            with self.lock:
                self.end = (self.end + data)[-4096:]
            if b"x" in data:
                self.arrived.set()

    def wait_for_match(self, pattern: bytes) -> re.Match[bytes]:
        deadline = time.monotonic() + 100
        while time.monotonic() < deadline:
            with self.lock:
                found = re.search(pattern, self.end)
            if found:
                return found
            time.sleep(0.005)
        raise AssertionError(f"{pattern!r} never came: {self.end[-500:]!r}")


def clear_line(terminal: Counting) -> None:
    terminal.type("\x1b")
    time.sleep(0.5)  # or Escape and the next key would be read as Alt and that key


def keys(terminal: Counting) -> list[float]:
    """Milliseconds between a letter typed and the same letter drawn."""
    delays = []
    for number in range(KEYS):
        if number % 40 == 0:
            clear_line(terminal)
        terminal.arrived.clear()
        sent = time.perf_counter()
        terminal.type("x")
        if not terminal.arrived.wait(5):
            raise AssertionError("a key drew nothing")
        delays.append((time.perf_counter() - sent) * 1000)
        time.sleep(0.05)
    return delays


def flood(terminal: Counting) -> float:
    """Seconds to print LINES lines, by the shell's own clock: it waits for whoever reads it."""
    clear_line(terminal)
    terminal.type(
        f"$w = [Diagnostics.Stopwatch]::StartNew(); $t = ('y' * 80 + \"`n\") * 100; "
        f"1..{LINES // 100} | % {{ [Console]::Write($t) }}; \"took $($w.ElapsedMilliseconds) ms\"\r")
    return int(terminal.wait_for_match(rb"took (\d+) ms")[1]) / 1000


def lost(terminal: Counting) -> str:
    """The characters, typed many times, that the shell did not always print back."""
    missing = dict.fromkeys("é€日🎉", 0)
    for number in range(TIMES):
        for character in missing:
            terminal.type(f"'{number}' + ':{character};'\r")
            deadline = time.monotonic() + 2
            while f"{number}:{character};".encode() not in terminal.end and time.monotonic() < deadline:
                time.sleep(0.01)
            missing[character] += f"{number}:{character};".encode() not in terminal.end
    return ", ".join(f"{character} {count}" for character, count in missing.items())


def memory(pid: int) -> float:
    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
            (f"f{index}", ctypes.c_size_t) for index in range(8)]

    counters = Counters(cb=ctypes.sizeof(Counters))
    handle = kernel32.OpenProcess(0x0410, False, pid)
    ctypes.windll.psapi.GetProcessMemoryInfo(wintypes.HANDLE(handle), ctypes.byref(counters), counters.cb)
    return counters.f1 / 1e6  # the working set


def main() -> None:
    folder = Path(tempfile.mkdtemp())
    os.environ["HUB_SESSIONS"] = str(folder)
    print(f"Windows {sys.getwindowsversion().build}, Python {sys.version.split()[0]}")
    for name, argv in (("alone", SHELL), ("in a session", [*DURABLE, "open", "measured", *SHELL])):
        terminal = Counting(argv)
        terminal.wait_for_match(rb"PS ")
        time.sleep(3)  # PowerShell still loads its line editor
        delays = sorted(keys(terminal))
        clear_line(terminal)
        missing = lost(terminal)
        seconds = flood(terminal)
        print(f"{name}: key {statistics.median(delays):.1f} ms, 95% under {delays[int(KEYS * 0.95)]:.1f} ms; "
              f"{LINES} lines in {seconds:.2f} s; lost out of {TIMES}: {missing}")
        if argv is not SHELL:
            print(f"holder: {memory(json.loads((folder / 'measured.json').read_text())['holder']):.0f} MB")
        terminal.close()
    begun = time.perf_counter()
    terminal = Counting([*DURABLE, "open", "measured"])
    terminal.wait_for_match(rb"took \d+ ms")
    print(f"reopened in {time.perf_counter() - begun:.2f} s")
    terminal.close()
    subprocess.run([*DURABLE, "close", "measured"], check=True)


if __name__ == "__main__":
    main()
