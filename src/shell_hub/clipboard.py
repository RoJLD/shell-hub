"""Copy a text to the clipboard with the program this system has for it."""

from __future__ import annotations

import shutil
import subprocess
import sys

# (program and arguments, encoding of what it reads). clip.exe reads UTF-16 with its mark, or garbles accents.
_WINDOWS = [(["clip.exe"], "utf-16"), (["clip"], "utf-16")]
_MAC = [(["pbcopy"], "utf-8")]
_LINUX = [(["wl-copy"], "utf-8"), (["xclip", "-selection", "clipboard"], "utf-8"),
          (["xsel", "--clipboard", "--input"], "utf-8")]


def programs(platform: str | None = None) -> list[tuple[list[str], str]]:
    """What to try, in order. Linux ends with clip.exe: under WSL it reaches the clipboard of Windows."""
    platform = platform or sys.platform
    if platform == "win32":
        return _WINDOWS
    if platform == "darwin":
        return _MAC
    return _LINUX + _WINDOWS[:1]


def copy(text: str, platform: str | None = None) -> bool:
    """True when a program took the text."""
    for argv, encoding in programs(platform):
        if not shutil.which(argv[0]):
            continue
        try:
            done = subprocess.run(argv, input=text.encode(encoding), stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL, timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if done.returncode == 0:
            return True
    return False
