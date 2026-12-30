"""hub doctor: what this machine and shell give the hub."""

from __future__ import annotations

import argparse
import os
import shutil
import sys

from .. import __version__, profiles, translate, usage
from ..messages import t
from ..store import (
    StoreError,
    load,
    problems,
    store_dir,
)
from ._common import SHELLS, Tty, detect_shell
from .update import installed_with


def cmd_doctor(args: argparse.Namespace) -> int:
    """What this machine and this shell give the hub; nothing is changed."""
    shell = args.shell or detect_shell()
    rows = [("hub", __version__), ("python", f"{sys.version.split()[0]} ({sys.platform})"),
            ("installed with", installed_with()),
            ("shell", shell + ("" if args.shell or os.environ.get("HUB_SHELL") else " " + t("(detected)"))),
            ("MSYSTEM", os.environ.get("MSYSTEM") or "-"),
            ("WSL", os.environ.get("WSL_DISTRO_NAME") or "-")]
    try:
        recipes = load()
        runnable = sum(1 for r in recipes if r.variant_for(shell))
        verified = sum(1 for r in recipes if r.is_verified(shell))
        rows.append(("store", t("{folder}: {recipes} recipes, {runnable} for {shell}, {verified} verified",
                                folder=store_dir(), recipes=len(recipes), runnable=runnable, shell=shell,
                                verified=verified)))
        found = problems(recipes)
        rows.append(("store check", t("ok") if not found else t("{problems} problems: run `hub check`", problems=len(found))))
    except StoreError as exc:
        rows.append(("store", t("unreadable: {exc}", exc=exc)))
    rows.append(("fzf", shutil.which("fzf") or (
        t("not found: the numbered list is used") if sys.platform == "win32" and os.environ.get("MSYSTEM")
        else t("not found: the built-in picker is used"))))  # the condition of picker._windows_session
    if shell in profiles.LINES:
        held = profiles.loaded_from(shell)
        rows.append(("Ctrl+G", t("loaded by {files}", files=", ".join(map(str, held))) if held else
                     t("needs Clink, then once: {line}", line=profiles.LINES[shell]) if shell == "cmd" else
                     t("not found in {profile}: add {line}", profile=profiles.NAMES[shell], line=profiles.line(shell))))
        for path in profiles.slow(shell):
            rows.append(("", t("faster: run `hub init`, then in {profile} replace the line with `hub shell-init` by {line}",
                               profile=path, line=profiles.line(shell))))
    tty = Tty()
    rows.append(("terminal", t("opened directly") if tty._opened else t("not opened: stdin and stderr are used")))
    tty.close()
    rows.append(("stdin is a terminal", t("yes") if sys.stdin.isatty() else t("no")))
    try:
        rows.append(("translator", translate.default_translator()))
    except StoreError:
        rows.append(("translator", t("none: set HUB_TRANSLATOR")))
    rows.append(("picks recorded", str(len(usage.entries()))))
    for name, value in rows:
        print(f"{t(name):<20} {value}")
    return 0


def register(sub) -> None:
    p = sub.add_parser("doctor", help="what this machine and shell give the hub; changes nothing")
    p.add_argument("--shell", choices=SHELLS)
    p.set_defaults(run=cmd_doctor)
