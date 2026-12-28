"""What the session costs, against the same shell without it: the delay of a key, the speed of a long output.

    python measure.py
"""

from __future__ import annotations

import ctypes
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes
from pathlib import Path

from conpty import kernel32
from terminal import Terminal

SHELL = ["pwsh", "-NoLogo", "-NoProfile"]
DURABLE = [sys.executable, str(Path(__file__).with_name("durable.py"))]
KEYS = 200
LINES = 100_000


def keys(terminal: Terminal) -> list[float]:
    """Milliseconds between a key sent and what it draws."""
    delays = []
    for number in range(KEYS):
        if number % 40 == 0:
            terminal.type("\x1b")  # empties the line
            time.sleep(0.5)
        terminal.arrived.clear()
        sent = time.perf_counter()
        terminal.type("x")
        if not terminal.arrived.wait(5):
            raise AssertionError("a key drew nothing")
        delays.append((time.perf_counter() - sent) * 1000)
        time.sleep(0.05)
    return delays


def flood(terminal: Terminal) -> float:
    """Seconds to print LINES lines, by the shell's own clock: it waits for whoever reads it."""
    terminal.type("\x1b")
    terminal.type(
        f"$w = [Diagnostics.Stopwatch]::StartNew(); $t = ('y' * 80 + \"`n\") * 100; "
        f"1..{LINES // 100} | % {{ [Console]::Write($t) }}; 'took ' + $w.ElapsedMilliseconds + ' ms'\r")
    terminal.wait_for("took ", 300)
    terminal.settle()
    return next(int(line.split()[1]) for line in terminal.lines() if line.startswith("took ")) / 1000


class Raw(Terminal):
    """Keeps no screen while it floods: pyte is far slower than what is measured."""

    fast = False

    def _draw(self) -> None:
        while data := self.console.read():
            if not self.fast or b"took " in data:
                with self.lock:
                    self.stream.feed(data)
            self.arrived.set()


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
        terminal = Raw(argv)
        terminal.wait_for("PS ")
        terminal.settle()
        delays = sorted(keys(terminal))
        terminal.fast = True
        seconds = flood(terminal)
        print(f"{name}: key {statistics.median(delays):.1f} ms, 95% under {delays[int(KEYS * 0.95)]:.1f} ms; "
              f"{LINES} lines in {seconds:.2f} s")
        if argv is not SHELL:
            print(f"holder: {memory(json.loads((folder / 'measured.json').read_text())['holder']):.0f} MB")
        terminal.close()
    begun = time.perf_counter()
    terminal = Raw([*DURABLE, "open", "measured"])
    terminal.wait_for("took ")
    print(f"reopened in {time.perf_counter() - begun:.2f} s")
    terminal.close()
    subprocess.run([*DURABLE, "close", "measured"], check=True)


if __name__ == "__main__":
    main()
