"""hub sessions: shells that go on when their window is closed, on Windows, and on a server from any system."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import uuid

from .. import linked
from ..messages import t
from ..sessions import shells, ssh
from ..sessions.places import State, checked, forget, name_for, names, read_state, state_file, write_state
from ..store import StoreError
from ._common import in_git_bash_window


def _on_windows() -> None:
    if sys.platform != "win32":
        raise StoreError(t("hub sessions is for Windows; on Linux and macOS, tmux does this. For a server: hub sessions open --ssh HOST"))


def _ago(seconds: float) -> str:
    minutes = max(0, int(seconds // 60))
    if minutes < 60:
        return t("{count} min", count=minutes)
    if minutes < 48 * 60:
        return t("{count} h", count=minutes // 60)
    return t("{count} days", count=minutes // (24 * 60))


def _no_session(name: str) -> StoreError:
    return StoreError(t("no session {name}: see hub sessions", name=name))


def _my_session() -> str | None:
    """The session this command is typed in."""
    if sys.platform != "win32":
        return None
    from ..sessions.system import ancestors

    above = {pid for pid, _ in ancestors()}
    for name in names():
        try:
            state = read_state(name)
        except StoreError:
            continue  # hub sessions says which one is damaged
        if state and state.holder in above:
            return name
    return None


def _my_shell() -> str:
    """The shell this command is typed in, when a session can run it."""
    if sys.platform == "win32":
        from ..sessions.system import ancestors

        for _, program in ancestors():
            if program.removesuffix(".exe") in ("pwsh", "powershell", "bash"):
                return program.removesuffix(".exe")
    return "pwsh" if shutil.which("pwsh") else "powershell"


OPEN, WAITING, STOPPED, ERROR = "open", "waiting", "stopped", "error"  # the words of --json: never translated


def _status(state: State) -> tuple[str, str]:
    """Its state, and what is wrong when it could not be asked."""
    if sys.platform != "win32":
        return STOPPED, ""
    from ..sessions.channel import INFO, connect

    try:
        connection = connect(state)
        if not connection:
            return STOPPED, ""
        with connection:
            connection.send_bytes(INFO)
            return (OPEN if json.loads(connection.recv_bytes())["attached"] else WAITING), ""
    except EOFError:
        return STOPPED, ""
    except StoreError as exc:
        return ERROR, str(exc)


def _said(state: str, problem: str) -> str:
    return problem or {OPEN: t("open"), WAITING: t("waiting"), STOPPED: t("stopped")}[state]


def _as_json() -> list[dict[str, object]]:
    """The sessions for another program. The key and the address of a session stay out: they let one type in it."""
    if sys.platform != "win32":
        return []  # tmux holds them there, not the hub
    found = []
    for name in names():
        shell = folder = host = agent = ""
        started, lot = 0.0, None
        try:
            state = read_state(name)
            if not state:
                continue  # closed meanwhile
            shell, started = state.shell or subprocess.list2cmdline(state.command), state.started
            agent = state.agent
            if state.shell == ssh.SHELL:
                host = ssh.host_of(state.command)
            else:
                folder = state.folder
            lot = linked.of(state.lot, folder)
            status, problem = _status(state)
        except (StoreError, OSError) as exc:
            status, problem = ERROR, str(exc)
        found.append({"name": name, "state": status, "problem": problem, "shell": shell, "folder": folder,
                      "host": host, "started": started, "agent": agent, "lot": lot.as_dict() if lot else None})
    return found


def _print_rows(rows: list[tuple[str, ...]]) -> None:
    widths = [max(map(len, column)) for column in zip(*rows, strict=True)]
    for row in rows:
        print("  ".join(cell.ljust(width) for cell, width in zip(row, widths, strict=True)).rstrip())


def _lot_said(lot: linked.Linked | None) -> str:
    """The item of a session in the list, and how much waits for the person."""
    if not lot:
        return ""
    return lot.id + (" " + t("({count} waiting for you)", count=len(lot.pending)) if lot.pending else "")


def _list_on(host: str) -> int:
    found = ssh.list_on(host)
    if found is None:
        print(t("{host} has neither tmux nor Zellij: nothing goes on there without a window", host=host))
    elif not found:
        print(t("no session on {host}; to open one: hub sessions open NAME --ssh {host}", host=host))
    else:
        _print_rows([(each.name, each.status, each.age if isinstance(each.age, str) else _ago(each.age), each.kind,
                      each.folder) for each in found])
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    if getattr(args, "ssh", None):
        return _list_on(args.ssh)
    if args.json:
        print(json.dumps(_as_json(), ensure_ascii=False, indent=2))
        return 0
    _on_windows()
    rows: list[tuple[str, ...]] = []
    mine = _my_session()
    for name in names():
        try:
            state = read_state(name)
        except (StoreError, OSError) as exc:
            print(f"hub: {exc}", file=sys.stderr)  # the others are still worth showing
            continue
        if state:
            far = state.shell == ssh.SHELL
            rows.append((f"{name} *" if name == mine else name, _said(*_status(state)), _ago(time.time() - state.started),
                         state.shell or subprocess.list2cmdline(state.command),
                         ssh.host_of(state.command) if far else state.folder,
                         _lot_said(linked.of(state.lot, "" if far else state.folder))))
    if not rows:
        print(t("no session; to open one here: hub sessions open"))
        return 0
    _print_rows(rows)
    return 0


def _wanted(args: argparse.Namespace) -> State:
    """The session to start: the one a restart left, else a new one."""
    if args.ssh:
        return State(id=uuid.uuid4().hex, shell=ssh.SHELL, command=ssh.attach_command(args.ssh, args.name),
                     folder=os.getcwd(), venv="", started=time.time(), address="", key="", holder=0, agent=args.agent)
    before = read_state(args.name)
    if before and not args.shell and not args.program:
        before.id, before.started = uuid.uuid4().hex, time.time()
        return before
    shell = "" if args.program else args.shell or _my_shell()
    command = args.program or [shells.program(shell)]
    if not shell and not shutil.which(command[0]):
        raise StoreError(t("{shell} was not found on this computer", shell=command[0]))
    return State(id=uuid.uuid4().hex, shell=shell, command=command, folder=os.getcwd(),
                 venv=os.environ.get("VIRTUAL_ENV", ""), started=time.time(), address="", key="", holder=0,
                 agent=args.agent)


def _same_server(name: str, host: str) -> bool:
    state = read_state(name)
    return state is not None and state.shell == ssh.SHELL and ssh.host_of(state.command) == host


def cmd_open(args: argparse.Namespace) -> int:
    if args.ssh:
        if args.shell or args.program:
            raise StoreError(t("--ssh opens the shell of the server: give neither a shell nor a program"))
        ssh.checked_host(args.ssh)
        args.name = checked(args.name or ssh.session_name(args.ssh))
        if sys.platform != "win32":
            # tmux or Zellij on the server keeps the session: nothing has to be held here.
            if args.lot:
                raise StoreError(t("--lot needs a session that the hub holds: on Windows only"))
            command = ssh.attach_command(args.ssh, args.name)
            os.execv(command[0], command)
    _on_windows()
    if sys.platform != "win32":
        return 2
    from ..sessions.start import reach, start
    from ..sessions.window import Console, attach

    if args.folder:
        os.chdir(args.folder)
    args.name = checked(args.name or name_for(os.getcwd()))
    if in_git_bash_window():
        raise StoreError(t("a session cannot open in the window of Git Bash: use Git Bash in Windows Terminal"))
    if not args.agent and (mine := _my_session()):
        raise StoreError(t("you are in the session {name}: leave it first, with F12", name=mine))
    lot = linked.find(args.lot, os.getcwd()).ref if args.lot else ""
    console = Console()
    connection = reach(args.name)
    if connection and (args.shell or args.program or args.ssh and not _same_server(args.name, args.ssh)):
        connection.close()
        raise StoreError(t("{name} already runs: open it without a shell, or choose another name", name=args.name))
    if not connection:
        wanted = _wanted(args)
        wanted.lot = lot or wanted.lot
        connection = start(args.name, wanted, console.size())
    elif lot and (state := read_state(args.name)):
        _link(args.name, state, lot)
    code = attach(connection, args.name, console)
    if code in ssh.LOST and (state := read_state(args.name)) and state.shell == ssh.SHELL:
        print(t("The connection to {host} failed or was cut. To connect again: hub sessions open {name}",
                host=ssh.host_of(state.command), name=args.name))
        return 255
    return code


def cmd_detach(args: argparse.Namespace) -> int:
    _on_windows()
    if sys.platform != "win32":
        return 2
    from ..sessions.channel import DETACH
    from ..sessions.start import reach

    name = args.name or _my_session()
    if not name:
        raise StoreError(t("you are in no session: give the name of the one to detach"))
    connection = reach(name)
    if not connection:
        raise _no_session(name)
    with connection:
        connection.send_bytes(DETACH)
        connection.recv_bytes()
    return 0


def _link(name: str, state: State, lot: str) -> None:
    """Write which item a session is for, through the session when it runs: it alone writes its file then."""
    if sys.platform != "win32":
        return
    from ..sessions.channel import LOT, connect

    connection = connect(state)
    if not connection:
        state.lot = lot
        write_state(name, state)
        return
    with connection:
        connection.send_bytes(LOT + lot.encode())
        if not connection.poll(10):  # an older hub opened it, and does not know this message
            raise StoreError(t("{name} was opened by an older hub: close it and open it again to give it an item",
                               name=name))
        connection.recv_bytes()


def _print_lot(lot: linked.Linked) -> None:
    how = t("chosen for this session") if lot.chosen_by == linked.CHOSEN else t("named by the git branch")
    print(f"{lot.title or t('not found in the Brain')}  [{lot.ref}]")
    print("  " + ", ".join(filter(None, (lot.status, how))))
    if not lot.pending:
        if lot.title:
            print("  " + t("nothing waits for you on it"))
        return
    kinds = {"decision": t("to decide"), "action": t("to do"), "permission": t("to allow")}
    print(t("waiting for you:"))
    for each in lot.pending:
        print(f"  {kinds[each.kind]}: {each.title}")
        if each.recommended:
            print("    " + t("recommended: {option}", option=each.recommended))
        if each.how:
            print(f"    {each.how}")


def cmd_lot(args: argparse.Namespace) -> int:
    _on_windows()
    name = args.name or _my_session()
    if not name:
        raise StoreError(t("you are in no session: give its name"))
    state = read_state(name)
    if not state:
        raise _no_session(name)
    folder = "" if state.shell == ssh.SHELL else state.folder
    if args.clear:
        _link(name, state, "")
        return 0
    if args.set:
        lot = linked.find(args.set, folder or os.getcwd())
        _link(name, state, lot.ref)
    else:
        found = linked.of(state.lot, folder)
        if not found:
            print(t("no item: neither chosen nor named by the git branch; to choose one: "
                    "hub sessions lot {name} --set ITEM", name=name))
            return 1
        lot = found
    _print_lot(lot)
    return 0


def cmd_rename(args: argparse.Namespace) -> int:
    _on_windows()
    if sys.platform != "win32":
        return 2
    from ..sessions.channel import RENAME, connect

    state = read_state(args.name)
    if not state:
        raise _no_session(args.name)
    taken = StoreError(t("a session is already called {name}", name=checked(args.new)))
    connection = connect(state)
    if connection:
        with connection:
            connection.send_bytes(RENAME + args.new.encode())
            if not connection.recv_bytes():
                raise taken
        return 0
    if args.new.lower() != args.name.lower() and state_file(args.new).exists():
        raise taken
    forget(args.name)
    write_state(args.new, state)
    return 0


def cmd_close(args: argparse.Namespace) -> int:
    _on_windows()
    if sys.platform != "win32":
        return 2
    from ..sessions.channel import connect
    from ..sessions.start import end

    code = 0
    for name in args.name:
        state = read_state(name)
        if not state:
            print(f"hub: {_no_session(name)}", file=sys.stderr)
            code = 2
            continue
        connection = connect(state)
        if not connection:
            forget(name)
            continue
        end(name, state, connection)
        if state.shell == ssh.SHELL:
            host = ssh.host_of(state.command)
            print(t("closed here; in tmux or Zellij it goes on: hub sessions list --ssh {host}", host=host))
    return code


def register(sub) -> None:
    p = sub.add_parser("sessions", help="shells that go on when their window is closed (Windows)")
    p.add_argument("--json", action="store_true", help="for another program")
    p.set_defaults(run=cmd_list)
    actions = p.add_subparsers(dest="action")
    q = actions.add_parser("list", help="the sessions, and what each is doing (the default)")
    which = q.add_mutually_exclusive_group()
    which.add_argument("--ssh", metavar="HOST", help="those of tmux and Zellij on this server, from any system")
    # Not said here, it stays as `hub sessions --json list` set it.
    which.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="for another program")
    q.set_defaults(run=cmd_list)
    q = actions.add_parser("open", help="open a session, or find it again; F12 leaves it without ending it")
    q.add_argument("name", nargs="?", help="default: the name of the current folder")
    q.add_argument("--shell", choices=shells.SHELLS, help="default: the shell you are in")
    q.add_argument("--ssh", metavar="HOST", help="on this server, in its tmux or Zellij; from any system")
    q.add_argument("--lot", metavar="ITEM", help="the item of the Brain it is for; default: the one the git branch names")
    # Given by `hub mcp`: which agent asked for the session, and where it must start.
    q.add_argument("--agent", default="", help=argparse.SUPPRESS)
    q.add_argument("--folder", help=argparse.SUPPRESS)
    q.add_argument("program", nargs="*", metavar="COMMAND", help="another program to run, after the name and --")
    q.set_defaults(run=cmd_open)
    q = actions.add_parser("detach", help="close the window of a session, which goes on")
    q.add_argument("name", nargs="?", help="default: the session you are in")
    q.set_defaults(run=cmd_detach)
    q = actions.add_parser("lot", help="the item of the Brain a session is for, and what waits for you on it")
    q.add_argument("name", nargs="?", help="default: the session you are in")
    change = q.add_mutually_exclusive_group()
    change.add_argument("--set", metavar="ITEM", help="choose the item: its id, or brain:PROJECT:ID")
    change.add_argument("--clear", action="store_true", help="forget the choice: the git branch says it again")
    q.set_defaults(run=cmd_lot)
    q = actions.add_parser("rename", help="give a session another name")
    q.add_argument("name")
    q.add_argument("new")
    q.set_defaults(run=cmd_rename)
    q = actions.add_parser("close", help="end sessions, with the programs that run in them")
    q.add_argument("name", nargs="+")
    q.set_defaults(run=cmd_close)
