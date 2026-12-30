"""What Claude Code ran by itself, kept with the commands of the sessions.

Claude Code runs its commands without a console: a session draws none of them. It tells them through its hooks, its
interface for this: at the end of each command it starts `hub agent-log add` and gives it a JSON on its input. The hook
is in its settings only when the person asks for it, with `hub agent-log on`.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from contextlib import closing
from pathlib import Path

from .errors import StoreError
from .messages import t
from .sessions import private
from .sessions.outputs import Outputs, keep_days, outputs_file

AGENT = "claude-code"
EVENTS = ("PostToolUse", "PostToolUseFailure")
TOOLS = ("Bash", "PowerShell")
# `async`: Claude Code does not wait for it. `args`: started directly, whatever the shell of the hooks is.
HOOK = {"type": "command", "command": "hub", "args": ["agent-log", "add"], "async": True, "timeout": 60}
PURGE_EVERY = 50  # commands

_SEQUENCE = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|[\]P_^X][^\x07\x1b]*(?:\x07|\x1b\\)|[ -/]*[0-~])")
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
_EXIT = re.compile(r"Exit code (-?\d{1,10})(?:\n|$)")


# --- The settings of Claude Code ---


def settings_file() -> Path:
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "settings.json"


def _ours(hook: object) -> bool:
    return isinstance(hook, dict) and hook.get("command") == HOOK["command"] and hook.get("args") == HOOK["args"]


def _settings(path: Path) -> dict:
    """What the file holds. One that is not understood is left alone."""
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return {}
    try:
        held = json.loads(text) if text.strip() else {}
        hooks = held.get("hooks", {})
        if all(isinstance(group["hooks"], list) for event in EVENTS for group in hooks.get(event, [])):
            return held
    except (ValueError, AttributeError, TypeError, KeyError):
        pass
    raise StoreError(t("{file} was not understood: nothing was changed", file=path))


def _write(path: Path, held: dict) -> None:
    """All of it or nothing; what was there stays beside it."""
    path = path.resolve()  # it may be a link to a folder of settings kept in git
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.with_name(path.name + ".hub.bak").write_bytes(path.read_bytes())
    draft = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    try:
        draft.write_text(json.dumps(held, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        draft.replace(path)
    finally:
        draft.unlink(missing_ok=True)


def is_on() -> bool:
    hooks = _settings(settings_file()).get("hooks", {})
    return all(any(_ours(hook) for group in hooks.get(event, []) for hook in group["hooks"]) for event in EVENTS)


def turn_on() -> bool:
    """Add the hook. False when it was there."""
    if is_on():
        return False
    turn_off()  # half of it may be there
    path = settings_file()
    held = _settings(path)
    for event in EVENTS:
        held.setdefault("hooks", {}).setdefault(event, []).append({"matcher": "|".join(TOOLS), "hooks": [HOOK]})
    _write(path, held)
    return True


def turn_off() -> bool:
    """Take the hook out, and nothing else. False when it was not there."""
    path = settings_file()
    held = _settings(path)
    hooks = held.get("hooks", {})
    found = False
    for event in EVENTS:
        groups = []
        for group in hooks.get(event, []):
            kept = [hook for hook in group["hooks"] if not _ours(hook)]
            if len(kept) == len(group["hooks"]):
                groups.append(group)
                continue
            found = True
            if kept:
                groups.append({**group, "hooks": kept})
        if groups:
            hooks[event] = groups
        else:
            hooks.pop(event, None)
    if found:
        if not hooks:
            held.pop("hooks", None)
        _write(path, held)
    return found


# --- One command ---


def _lines(text: str) -> list[str]:
    """The output as it read on a screen: no colours, and of a progress bar its last state."""
    text = _SEQUENCE.sub("", text).replace("\r\n", "\n").rstrip()
    return [_CONTROL.sub("", line.rstrip("\r").rpartition("\r")[2]) for line in text.split("\n")] if text else []


def _result(event: dict) -> tuple[int | None, str]:
    """The exit code, None when it is not known, and the output."""
    if event["hook_event_name"] == "PostToolUseFailure":
        error = str(event.get("error") or "")
        said = _EXIT.match(error)
        return (int(said[1]), error[said.end():]) if said else (None, error)
    answer = event.get("tool_response")
    if not isinstance(answer, dict):
        return None, answer if isinstance(answer, str) else ""
    # In the background, it only started. With an interpretation, it is a code other than 0 that is no failure, as
    # that of a grep that finds nothing.
    unknown = answer.get("backgroundTaskId") or answer.get("returnCodeInterpretation") or answer.get("interrupted")
    output = "\n".join(filter(None, (str(answer.get(name) or "") for name in ("stdout", "stderr"))))
    return None if unknown else 0, output


def _session() -> tuple[str, str]:
    """The name and the id of the session of `hub sessions` this process runs in, or two empty texts."""
    if sys.platform != "win32":
        return "", ""
    from .sessions.places import names, read_state
    from .sessions.system import ancestors

    above = {pid for pid, _ in ancestors()}
    for name in names():
        try:
            state = read_state(name)
        except (StoreError, OSError):
            continue  # hub sessions says which one is damaged
        if state and state.holder in above:
            return name, state.id
    return "", ""


def add(text: str) -> int | None:
    """Keep the command this JSON of Claude Code tells. Its number, or None when there is nothing to keep."""
    now = time.time()
    try:
        event = json.loads(text)
        if event["hook_event_name"] not in EVENTS or event["tool_name"] not in TOOLS:
            return None
        command = event["tool_input"]["command"].replace("\r\n", "\n")
        code, output = _result(event)
        started = now - float(event.get("duration_ms") or 0) / 1000
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise StoreError(t("what Claude Code said of its command was not understood: {reason}", reason=repr(exc))) from exc
    command = _CONTROL.sub("", command).strip()
    days = keep_days()
    if not command or not days:
        return None
    unsafe = private.looks_secret(command)
    lines, hidden = private.hide(_lines(output))
    if lines and (unsafe or private.shows_secrets(command)):
        lines, hidden = [private.HIDDEN], len(_lines(output))
    name, session_id = _session()
    with closing(Outputs(outputs_file(), patience=30)) as outputs:
        number = outputs.start(name, session_id, private.HIDDEN if unsafe else command,
                               _CONTROL.sub("", str(event.get("cwd") or "")), started, AGENT)
        outputs.write(number, lines, hidden)
        outputs.finish(number, now, code)
        if number % PURGE_EVERY == 0:
            outputs.purge(days)
    return number
