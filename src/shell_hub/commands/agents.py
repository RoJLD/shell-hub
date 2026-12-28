"""hub agents: the coding agents of this computer, what each is doing and which one waits for an answer."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time

from ..agents import DONE, FAILED, IDLE, STOPPED, WAITING, WORKING, Agent, now_waiting, read
from ..messages import t
from ..notice import notify
from ..store import StoreError

EVERY = 3.0  # seconds between two looks


def _state(agent: Agent) -> str:
    said = {WAITING: t("waits for you"), WORKING: t("working"), DONE: t("finished"), FAILED: t("in error"),
            IDLE: t("idle"), STOPPED: t("was stopped")}.get(agent.state, agent.state)
    return f"{said}: {_asked(agent)}" if agent.waiting_for and agent.state == WAITING else said


def _asked(agent: Agent) -> str:
    # The words of Claude Code; one that is not here is shown as it is.
    return {"permission prompt": t("a permission"), "input needed": t("an answer"),
            "sandbox request": t("a permission of the sandbox"), "worker request": t("a request of a worker"),
            "dialog open": t("an open dialog")}.get(agent.waiting_for, agent.waiting_for)


def _ago(seconds: float) -> str:
    minutes = max(0, int(seconds // 60))
    if minutes < 60:
        return t("{count} min", count=minutes)
    if minutes < 48 * 60:
        return t("{count} h", count=minutes // 60)
    return t("{count} days", count=minutes // (24 * 60))


def _reach(agent: Agent) -> str:
    """The command that shows this agent."""
    if agent.session:
        return f"hub sessions open {agent.session}"
    return f"claude attach {agent.id}" if agent.id else ""


def _place(agents: list[Agent]) -> None:
    """Find which agents run in a session of `hub sessions`."""
    if sys.platform != "win32":
        return
    from ..sessions.places import names, read_state
    from ..sessions.system import ancestors

    holders = {}
    for name in names():
        try:
            state = read_state(name)
        except (StoreError, OSError):
            continue  # hub sessions says which one is damaged
        if state:
            holders[state.holder] = name
    for agent in agents:
        # One in the background belongs to no window, even when it was first asked for in a session.
        if holders and agent.pid and not agent.background:
            agent.session = next((holders[pid] for pid, _ in ancestors(agent.pid) if pid in holders), "")


def _look(everyone: bool) -> tuple[list[Agent], int]:
    """The agents to show, and how many old ones are left out."""
    found = read()
    shown = [agent for agent in found if everyone or not agent.old]
    _place(shown)
    return shown, len(found) - len(shown)


def _lines(agents: list[Agent], hidden: int) -> list[str]:
    now = time.time()
    rows = [(_state(a), a.name or a.key[:8], _ago(now - a.started), a.project or a.folder, _reach(a)) for a in agents]
    widths = [max(len(row[i]) for row in rows) for i in range(4)] if rows else []
    lines = ["  ".join([*(cell.ljust(width) for cell, width in zip(row, widths, strict=False)), row[4]]).rstrip()
             for row in rows] or [t("no agent is running")]
    if hidden:
        lines.append(t("{count} older ones have ended: hub agents --all", count=hidden))
    return lines


def _takes_sequences() -> bool:
    """Is this a terminal that can be drawn again in place?"""
    if not sys.stdout.isatty():
        return False
    if sys.platform != "win32":
        return True
    import ctypes
    import msvcrt

    mode = ctypes.c_uint32()
    handle = ctypes.c_void_p(msvcrt.get_osfhandle(sys.stdout.fileno()))
    kernel = ctypes.windll.kernel32
    return bool(kernel.GetConsoleMode(handle, ctypes.byref(mode)) and kernel.SetConsoleMode(handle, mode.value | 0x4))


def _tell(agent: Agent) -> None:
    where = agent.project or agent.folder
    notify(t("{name} waits for you", name=agent.name or where or "Claude Code"),
           " - ".join(filter(None, (_asked(agent), where, _reach(agent)))))


def _watch(everyone: bool) -> int:
    agents, hidden = _look(everyone)  # a Claude Code that cannot answer is said at once
    terminal = _takes_sequences()
    shown: list[str] = []
    problem = ""
    if terminal:
        print("\x1b[?1049h\x1b[?25l", end="")  # a screen of its own: what was there comes back at the end
    try:
        while True:
            lines = [*_lines(agents, hidden), *([problem] if problem else [])]
            if terminal:
                size = shutil.get_terminal_size()
                lines = [line[:size.columns - 1] for line in [*lines, "", t("Ctrl+C to leave")][:size.lines - 1]]
            if lines != shown:
                print("\x1b[H" + "".join(f"{line}\x1b[K\n" for line in lines) + "\x1b[J" if terminal
                      else "\n".join([*lines, ""]), end="" if terminal else "\n", flush=True)
                shown = lines
            time.sleep(EVERY)
            before = agents
            try:
                agents, hidden = _look(everyone)
                problem = ""
            except StoreError as exc:
                problem = f"hub: {exc}"  # an update of Claude Code, say: the next look may do
            for agent in now_waiting(before, agents):
                _tell(agent)
                if terminal:
                    print("\a", end="", flush=True)
    except KeyboardInterrupt:
        return 0
    finally:
        if terminal:
            print("\x1b[?25h\x1b[?1049l", end="", flush=True)


def cmd_agents(args: argparse.Namespace) -> int:
    if args.watch:
        return _watch(args.all)
    agents, hidden = _look(args.all)
    if args.json:
        print(json.dumps([agent.as_dict() for agent in agents], ensure_ascii=False, indent=2))
    else:
        print("\n".join(_lines(agents, hidden)))
    return 0


def register(sub) -> None:
    p = sub.add_parser("agents", help="the Claude Code agents of this computer: who works, who waits for you")
    p.add_argument("--all", action="store_true", help="also those that have ended and are more than a day old")
    how = p.add_mutually_exclusive_group()
    how.add_argument("--watch", action="store_true", help="keep the list up to date, and notify when an agent waits")
    how.add_argument("--json", action="store_true", help="for another program")
    p.set_defaults(run=cmd_agents)
