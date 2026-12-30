"""hub shift: play a planned series of gestures, one command at a time, and stop at the first that fails."""

from __future__ import annotations

import argparse
import math
import sys
import time

from .. import danger, shift
from ..messages import t
from ..store import StoreError
from ._common import SHELLS, Tty, detect_shell, one_line


def _minutes(step: shift.Step) -> str:
    return t("{count} min", count=f"{step.minutes:g}") if step.minutes is not None else t("time not known")


def _describe(found: shift.Shift, at: int | None = None) -> None:
    print(f"{found.title}  [{found.id}]")
    if found.heavy:
        print(t("heavy: no way back, or it cuts an access"))
    for name, values in ((t("needs"), found.requires), (t("before it"), found.after), (t("to confirm"), found.conditions),
                         (t("never at"), found.forbidden)):
        if values:
            print(f"{name:<12} {', '.join(values)}")
    for i, step in enumerate(found.steps):
        mark = " " if at is None else ">" if i == at else "✓" if i < at else " "
        who = "  · " + step.who if step.who else ""
        print(f"{mark} {i + 1:>2}. {step.title}  ({_minutes(step)}){who}")
        for command in step.commands:
            print(f"        {command.shell:<5} {one_line(command.text)}")
            if command.expected:
                print(f"              {t('expected: {proof}', proof=command.expected)}")
        if not step.commands:
            print(f"        {t('no command: a gesture')}" + (f", {t('expected: {proof}', proof=step.expected)}"
                                                             if step.expected else ""))
        if step.unread:
            print(f"        {t('{count} code fences with no language are not read as commands', count=step.unread)}")
    for title in found.back:
        print(f"     -  {title}")


def _yes(tty: Tty, question: str) -> bool | None:
    """True or False once the person said so; None when they gave no answer. Enter alone is no answer."""
    for _ in range(3):
        answer = tty.ask(f"{question} {t('[y/n, empty to cancel]')} ")
        if not answer:
            return None
        if answer.lower() in ("y", "yes", "o", "oui"):
            return True
        if answer.lower() in ("n", "no", "non"):
            return False
    return None


def _stopped(tty: Tty, run: shift.Run) -> None:
    tty.say(t("hub: stopped at {step}. Nothing more is given.", step=run.current.title))
    for title in run.shift.back:
        tty.say(t("     in the sheet, not a step: {title}", title=title))
    tty.say(t("     hub shift retry takes it again there, hub shift quit ends it"))


def _show_step(tty: Tty, run: shift.Run) -> None:
    step = run.current
    part = f" ({run.command + 1}/{len(step.commands)})" if len(step.commands) > 1 else ""
    who = "  · " + step.who if step.who else ""
    tty.say(f"{run.step + 1}/{len(run.shift.steps)}  {step.title}{part}{who}")
    if run.expected:
        tty.say(f"     {t('expected: {proof}', proof=run.expected)}")


def advance(tty: Tty, shell: str) -> str | None:
    """Ask for the proof of what was given last, then give the next command. None when there is none to give."""
    run = shift.current()
    if run is None:
        tty.say(t("hub: no shift is open: hub shift start <sheet>"))
        return None
    if run.state == shift.STOPPED:
        _stopped(tty, run)
        return None
    while True:
        if run.given:
            _show_step(tty, run)
            there = _yes(tty, t("Is the proof there?") if run.expected else t("Did it work?"))
            if there is None:
                return None
            if not there:
                run.failed(tty.ask(t("What did you see? (empty: nothing to note) ")) or "")
                _stopped(tty, run)
                return None
            before = run.current
            run.proved()
            if run.state == shift.DONE:
                tty.say(t("hub: the shift is over, every proof was there: {title}", title=run.shift.title))
                return None
            if run.current is not before and before.may_stop:
                tty.say(t("     you may stop here"))
            if run.current is not before and before.then_within_h is not None:
                tty.say(t("     the next step must start within {hours} h", hours=f"{before.then_within_h:g}"))
        left = run.not_before - time.time()
        if left > 0:
            tty.say(t("hub: the sheet asks to wait {count} min more before {step}", count=math.ceil(left / 60),
                      step=run.current.title))
            return None
        if hours := shift.forbidden_now(run.shift, time.time()):
            tty.say(t("hub: the sheet forbids {hours}: nothing is given now", hours=hours))
            return None
        _show_step(tty, run)
        what = run.what
        if what is None:
            tty.say(t("     no command: do what the sheet says, {file}", file=run.shift.file))
            run.give()
            continue
        if not _fits(what.shell, shell):
            tty.say(t("hub: this command is written for {wanted}, and this is {shell}: open the right shell",
                      wanted=what.shell, shell=shell))
            return None
        if effects := danger.guess(what.text, shell):
            tty.say(t("hub: this command {effects}: read it before you press Enter", effects=danger.said(effects)))
        return what.text


def _fits(wanted: str, shell: str) -> bool:
    return wanted == shell or wanted == "bash" and shell == "zsh"


def given() -> None:
    """The command is on the person's line."""
    if run := shift.current():
        run.give()


def _open() -> shift.Run:
    run = shift.current()
    if run is None:
        raise StoreError(t("no shift is open: hub shift start <sheet>"))
    return run


def cmd_status(args: argparse.Namespace) -> int:
    run = shift.current()
    if run is None:
        print(t("no shift is open: hub shift start <sheet>"))
        return 1
    _describe(run.shift, run.step)
    if run.state == shift.STOPPED:
        why = run.log[-1].get("why") if run.log else ""
        print(t("stopped at {step}", step=run.current.title) + (f" : {why}" if why else ""))
    elif run.given:
        print(t("the proof of {step} is awaited: Ctrl+G asks for it", step=run.current.title))
    else:
        print(t("Ctrl+G gives the next command"))
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    _describe(shift.load(args.file))
    return 0


def cmd_start(args: argparse.Namespace) -> int:
    found = shift.load(args.file)
    if shift.is_open():
        raise StoreError(t("a shift is already open: hub shift shows it, hub shift quit ends it"))
    if hours := shift.forbidden_now(found, time.time()):
        raise StoreError(t("the sheet forbids {hours}: not started", hours=hours))
    _describe(found)
    tty = Tty()
    try:
        asked = [*(t("Is it there: {name}?", name=n) for n in found.requires),
                 *(t("Did it end, its delay over: {name}?", name=n) for n in found.after),
                 *(t("Does it hold: {name}?", name=n) for n in found.conditions)]
        for question in [*asked, t("Start this shift?")]:
            if not _yes(tty, question):
                tty.say(t("hub: not started"))
                return 1
    finally:
        tty.close()
    shift.start(found)
    print(t("started: Ctrl+G gives the first command. The hub runs nothing: you press Enter"))
    return 0


def cmd_next(args: argparse.Namespace) -> int:
    tty = Tty()
    try:
        command = advance(tty, args.shell or detect_shell())
        if command is None:
            return 1
        sys.stdout.flush()
        raw = getattr(sys.stdout, "buffer", None)  # as `hub pick`: no CR LF inside a command on Windows
        if raw is None:
            sys.stdout.write(command + "\n")
        else:
            raw.write((command + "\n").encode("utf-8"))
        sys.stdout.flush()
        given()
        return 0
    finally:
        tty.close()


def cmd_retry(args: argparse.Namespace) -> int:
    run = _open()
    run.retry()
    print(t("taken again at {step}: Ctrl+G gives its command", step=run.current.title))
    return 0


def cmd_quit(args: argparse.Namespace) -> int:
    try:
        run = shift.current()
    except StoreError as exc:
        print(f"hub: {exc}", file=sys.stderr)
        run = None
    if run:
        run.give_up()
    elif not shift.forget():
        print(t("no shift is open: hub shift start <sheet>"))
        return 1
    print(t("ended before its last step. What was done stays noted in {folder}", folder=shift._folder()))
    return 0


def register(sub) -> None:
    p = sub.add_parser("shift", help="play a planned series of commands from its sheet, one at a time, up to the first "
                                     "that fails (the format of `brain shift check`)")
    p.set_defaults(run=cmd_status)
    acts = p.add_subparsers(dest="act")
    for name, run, text in (("show", cmd_show, "read a sheet: its steps, commands and proofs; starts nothing"),
                            ("start", cmd_start, "confirm what must hold, then open the shift")):
        one = acts.add_parser(name, help=text)
        one.add_argument("file", help="the sheet (.md), or the data file beside a frozen one (.yaml)")
        one.set_defaults(run=run)
    one = acts.add_parser("next", help="ask for the proof, then print the next command (Ctrl+G does the same)")
    one.add_argument("--shell", choices=SHELLS)
    one.set_defaults(run=cmd_next)
    acts.add_parser("retry", help="take a stopped shift again, at the command that failed").set_defaults(run=cmd_retry)
    acts.add_parser("quit", help="end the shift before its last step").set_defaults(run=cmd_quit)
