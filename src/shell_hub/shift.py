"""A shift, played step by step: a planned series of gestures, read from the Brain's format and never run by the hub.

The Brain defines the format (`brain shift check`, its docs/shift.md): a Markdown sheet cut in blocks, and a few lines
of data, in the sheet's front matter or in a file beside a frozen sheet. The hub adds no key to it. It reads in the
prose of each block what a person reads there:

- its commands: the code fences marked with a shell (```` ```powershell ````, ```` ```bash ````). Another fence is
  not a command: a fence with no language is often an output;
- the proof expected after a command: a line that starts with `Expected:` or `Attendu :`, below the fence or as a
  comment in it;
- who plays it: a line that starts with `Who:` or `Exécutant :`, in the block or as a comment.

The person starts a shift. From then on the hub gives one command at a time, and the next one only once they said that
the proof is there. At the first no, the shift stops. A sheet that changes meanwhile stops it too: what is played is
what was read at the start.

The run is kept in `shifts/current.json` of the hub's home, then beside it under its date: the steps, the answers and
their times, never the commands.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from .brain import _clean
from .errors import StoreError
from .home import hub_home
from .messages import t
from .secrets import looks_secret

RUN_V = 1
RUNNING, STOPPED, DONE, GIVEN_UP = "running", "stopped", "done", "given up"
LARGEST = 2_000_000  # bytes: a bigger file is no sheet
LANGUAGES = {"powershell": "pwsh", "pwsh": "pwsh", "ps1": "pwsh", "bash": "bash", "sh": "bash", "shell": "bash",
             "zsh": "zsh", "fish": "fish", "cmd": "cmd", "bat": "cmd", "batch": "cmd", "nu": "nu"}
_Loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
_EOL = re.compile(r"\r\n|\r|\n")
_FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)$")
_HEADING = re.compile(r" {0,3}(#{1,6})[ \t]+(.*?)(?:[ \t]+#+)?[ \t]*$")
_LABEL_END = re.compile(r"\s*(?::|\(|\s[—–-]\s|$)")
_EXPECTED = re.compile(r"\W*(?:expected|proof|attendue?s?|preuve)\b[^:]{0,60}?\s*:(.*)$", re.IGNORECASE)
_WHO = re.compile(r"\W*(?:(?:who|played by|qui)\b\W*?|ex[ée]cutante?s?\b[^:]{0,60}?)\s*:(.*)$", re.IGNORECASE)
_COMMENT = re.compile(r"^\s*(?:#|::|rem\s)\s*(.*)$", re.IGNORECASE)
_HOURS = re.compile(r"([01]\d|2[0-3]):([0-5]\d)-([01]\d|2[0-3]):([0-5]\d)")
_HIDDEN = re.compile(r"[^\S\n\t ]|[\x00-\x08\x0b-\x1f\x7f-\x9f\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff]")


@dataclass
class Command:
    shell: str
    text: str
    expected: str = ""


@dataclass
class Step:
    id: str
    title: str
    who: str = ""
    expected: str = ""  # of a step with no command
    commands: list[Command] = field(default_factory=list)
    minutes: float | None = None
    may_stop: bool = True
    wait_min: float = 0
    then_within_h: float | None = None
    unread: int = 0  # code fences with no language


@dataclass
class Shift:
    id: str
    title: str
    file: Path
    hash: str  # of the data and of the sheet together
    heavy: bool
    steps: list[Step]
    requires: list[str] = field(default_factory=list)
    conditions: list[str] = field(default_factory=list)
    back: list[str] = field(default_factory=list)  # headings of the sheet that are no step: a way back
    forbidden: list[str] = field(default_factory=list)
    tz: str = ""
    after: list[str] = field(default_factory=list)


# --- the sheet --------------------------------------------------------------------------------------------------

def _read(path: Path) -> bytes:
    try:
        if not path.is_file():
            raise StoreError(t("{file}: no such file", file=path))
        if path.stat().st_size > LARGEST:
            raise StoreError(t("{file}: too large for a sheet", file=path))
        return path.read_bytes()
    except OSError as exc:
        raise StoreError(f"{path}: {exc.strerror or exc}") from exc


def _text(raw: bytes, path: Path) -> str:
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise StoreError(t("{file}: not UTF-8 text", file=path)) from None


def _beside(folder: Path, said: object) -> tuple[Path, bytes]:
    """The file a `{file, sha256}` names, its hash checked. Only a relative path is opened: a network path alone would
    send the machine's credentials to the host it names."""
    entry = said if isinstance(said, dict) else {}
    name = str(entry.get("file") or "")
    if not name or re.match(r"[/\\]|[A-Za-z]:", name) or not name.isprintable():
        raise StoreError(t("a file of the shift has no relative path: {name}", name=ascii(name)))
    path = folder / name
    raw = _read(path)
    if hashlib.sha256(raw).hexdigest() != entry.get("sha256"):
        raise StoreError(t("{file} changed since the shift was frozen: its SHA-256 is another", file=path))
    return path, raw


def _slug(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")


def _block_id(heading: str, word: str) -> str:
    """The id a block's heading gives its step, as `brain shift check` reads it; "" for another heading."""
    first, _, rest = heading.partition(" ")
    rest = rest.strip()
    if first.casefold() != word.casefold() or not rest:
        return ""
    end = _LABEL_END.search(rest)
    return _slug(f"{first} {rest[:end.start() if end else None]}")


@dataclass
class _Section:
    title: str
    level: int
    parts: list[tuple[str | None, list[str]]] = field(default_factory=list)  # (a fence's language, or None for prose; lines)


def _sections(text: str, path: Path) -> list[_Section]:
    """The headings of the sheet in order, each with its prose and its code fences."""
    out = [_Section("", 7)]
    fence = ""
    for line in _EOL.split(text):
        mark = _FENCE.match(line)
        if fence:
            if mark and mark[1][0] == fence[0] and len(mark[1]) >= len(fence) and not mark[2].strip():
                fence = ""
                out[-1].parts.append((None, []))
            else:
                out[-1].parts[-1][1].append(line)
            continue
        if mark and not (mark[1][0] == "`" and "`" in mark[2]):
            fence = mark[1]
            out[-1].parts.append(((mark[2].split() or [""])[0].strip("{}.").lower(), []))
            continue
        heading = _HEADING.match(line)
        if heading and heading[2]:
            out.append(_Section(heading[2], len(heading[1])))
            continue
        if not out[-1].parts or out[-1].parts[-1][0] is not None:
            out[-1].parts.append((None, []))
        out[-1].parts[-1][1].append(line)
    if fence:
        raise StoreError(t("{file}: a code fence is never closed", file=path))
    return out


def _said(pattern: re.Pattern, lines: list[str], comments: bool = False) -> str | None:
    """What the first line of its kind says; "" when it announces what follows, None when there is no such line."""
    for line in lines:
        if comments:
            comment = _COMMENT.match(line)
            if not comment:
                continue
            line = comment[1]
        if found := pattern.match(line):
            return _clean(found[1]).strip("*_ ")
    return None


def _step(data: dict, sections: list[_Section], path: Path) -> Step:
    step = Step(str(data["id"]), _clean(sections[0].title), minutes=data.get("min"), may_stop=data.get("stop") is not False,
                wait_min=data.get("wait_min") or 0, then_within_h=data.get("then_within_h"))
    announced = False  # `Expected:` alone on its line: the fence below it holds the proof

    def expect(proof: str) -> None:
        if not step.commands:
            step.expected = step.expected or proof
        elif not step.commands[-1].expected:
            step.commands[-1].expected = proof

    for language, lines in (part for section in sections for part in section.parts):
        if language is None:
            step.who = step.who or _said(_WHO, lines) or ""
            said = _said(_EXPECTED, lines)
            if said:
                expect(said)
            announced = said == "" or announced and not any(line.strip() for line in lines)
            continue
        text = "\n".join(lines).strip("\n")
        if announced and language not in LANGUAGES:
            expect(_clean(" ⏎ ".join(line.strip() for line in lines if line.strip())))
            announced = False
            continue
        announced = False
        if language not in LANGUAGES:
            step.unread += not language
            continue
        if not text.strip():
            continue
        if _HIDDEN.search(text):
            raise StoreError(t("{file}: {step} holds a character that does not show: the hub does not put it on a line",
                               file=path, step=step.id))
        step.who = step.who or _said(_WHO, lines, comments=True) or ""
        step.commands.append(Command(LANGUAGES[language], text, _said(_EXPECTED, lines, comments=True) or ""))
    return step


def _find(start: str, sections: list[_Section]) -> list[int]:
    exact = [i for i, s in enumerate(sections) if s.title == start]
    return exact if len(exact) == 1 else [i for i, s in enumerate(sections) if s.title and s.title.startswith(start)]


def _texts(value: object) -> list[str]:
    return [_clean(v) for v in value if isinstance(v, (str, int))] if isinstance(value, list) else []


def _conditions(value: object) -> list[str]:
    out = []
    for one in value if isinstance(value, list) else []:
        if isinstance(one, dict) and one.get("human"):
            out.append(_clean(one["human"]))
        elif isinstance(one, dict) and one.get("probe"):
            out.append(_clean(f"{one['probe']} {one.get('arg') or ''}"))
        else:
            raise StoreError(t("a condition of the shift names neither a probe nor what a person confirms"))
    return out


def load(file: str | Path) -> Shift:
    """A shift from its sheet (`.md`, the data in its front matter) or from the data file beside a frozen sheet."""
    path = Path(file).expanduser().resolve()
    raw = _read(path)
    text = _text(raw, path)
    if path.suffix.lower() in (".yaml", ".yml"):
        head, sheet_path = text, None
    else:
        lines = _EOL.split(text)
        end = next((i for i, line in enumerate(lines[1:], 1) if line.rstrip() == "---"), 0)
        if lines[0].rstrip() != "---" or not end:
            raise StoreError(t("{file} is not a shift: a sheet starts with its data between two lines ---", file=path))
        head, sheet, sheet_path = "\n".join(lines[1:end]), "\n".join(lines[end + 1:]), path
    try:
        data = yaml.load(head, Loader=_Loader)  # noqa: S506 (a safe loader)
    except (yaml.YAMLError, ValueError, RecursionError) as exc:
        raise StoreError(f"{path}: {' '.join(str(exc).split())}") from exc
    if not isinstance(data, dict) or data.get("v") != 1:
        raise StoreError(t("{file} is not a shift this hub reads (v: 1 of the Brain's format)", file=path))
    whole = hashlib.sha256(raw)
    if sheet_path is None:
        sheet_path, sheet_raw = _beside(path.parent, data.get("sheet"))
        whole.update(sheet_raw)
        sheet = _text(sheet_raw, sheet_path)
    for entry in data.get("frozen") or []:
        _beside(path.parent, entry)
    return _shift(data, _sections(sheet, sheet_path), path, whole.hexdigest())


def _shift(data: dict, sections: list[_Section], path: Path, digest: str) -> Shift:
    word = str(data.get("block_word") or "Block")
    blocks = {i: b for i, s in enumerate(sections) if (b := _block_id(s.title, word))}
    steps = [s for s in data.get("steps") or [] if isinstance(s, dict) and s.get("id")]
    if not steps or len(steps) != len(data["steps"]):
        raise StoreError(t("{file}: a shift needs its steps, each with an id", file=path))
    starts: list[int] = []
    for step in steps:
        hits = (_find(str(step["heading"]), sections) if step.get("heading")
                else [i for i, b in blocks.items() if b == step["id"]])
        if len(hits) != 1 or hits[0] in starts:
            raise StoreError(t("{file}: step {step} must have one heading of its own in the sheet: "
                               "`brain shift check` says more", file=path, step=step["id"]))
        starts.append(hits[0])
    back = [i for start in _texts(data.get("outside")) for i in _find(start, sections)]
    if lost := [sections[i].title for i in blocks if i not in starts and i not in back]:
        raise StoreError(t("{file}: the block « {title} » of the sheet is no step of the shift", file=path,
                           title=_clean(lost[0])))
    borders = {*starts, *back, *blocks}

    def body(start: int) -> list[_Section]:
        """A block goes on to the next one, or to a heading of its level: its sub-headings are its own."""
        end = start + 1
        while end < len(sections) and end not in borders and sections[end].level > sections[start].level:
            end += 1
        return sections[start:end]

    return Shift(_clean(data.get("id")) or path.stem, _clean(data.get("title")) or path.stem, path, digest,
                 data.get("class") == "heavy", [_step(s, body(i), path) for s, i in zip(steps, starts, strict=True)],
                 _texts(data.get("requires")), _conditions(data.get("conditions")), [_clean(sections[i].title) for i in back],
                 _texts(data.get("forbidden")), str(data.get("tz") or ""),
                 [_clean(a.get("shift")) for a in data.get("after") or [] if isinstance(a, dict)])


def forbidden_now(shift: Shift, now: float) -> str:
    """The forbidden hours the clock is in, "" when it is in none."""
    if not shift.forbidden:
        return ""
    try:
        clock = datetime.fromtimestamp(now, ZoneInfo(shift.tz))
    except (KeyError, ValueError, OSError):  # Windows has no time zones of its own: tzdata may be missing
        clock = datetime.fromtimestamp(now)
    minute = clock.hour * 60 + clock.minute
    for hours in shift.forbidden:
        found = _HOURS.fullmatch(hours)
        if not found:
            raise StoreError(t("forbidden hours that cannot be read: {hours}", hours=hours))
        a, b, c, d = map(int, found.groups())
        start, end = a * 60 + b, c * 60 + d
        if start <= minute < end if start < end else minute >= start or minute < end:
            return hours
    return ""


# --- the run ----------------------------------------------------------------------------------------------------

@dataclass
class Run:
    """Where the person is: the step, the command of the step, and whether it was put on their line."""

    shift: Shift
    started: float
    step: int = 0
    command: int = 0
    given: bool = False
    state: str = RUNNING
    not_before: float = 0  # the wait a step asks for after it
    log: list[dict] = field(default_factory=list)

    @property
    def current(self) -> Step:
        return self.shift.steps[self.step]

    @property
    def what(self) -> Command | None:
        """The command to play, or None when the step is a gesture with no command."""
        commands = self.current.commands
        return commands[self.command] if self.command < len(commands) else None

    @property
    def expected(self) -> str:
        return self.what.expected if self.what else self.current.expected

    def _note(self, said: str, why: str = "") -> None:
        self.log.append({"at": round(time.time(), 3), "step": self.current.id, "command": self.command + 1, "said": said,
                         **({"why": why} if why else {})})

    def give(self) -> None:
        """The command goes on the person's line, or the gesture was shown to them."""
        self.given = True
        self._note("given")
        save(self)

    def proved(self) -> None:
        """The proof is there: on to the next command. Refused when nothing was given: no step is passed unseen."""
        self._must(RUNNING)
        if not self.given:
            raise StoreError(t("nothing was given yet for {step}: Ctrl+G, or hub shift next, gives its command",
                               step=self.current.id))
        self._note("proved")
        self.given = False
        done = self.current
        if self.command + 1 < len(done.commands):
            self.command += 1
        elif self.step + 1 < len(self.shift.steps):
            self.step, self.command = self.step + 1, 0
            self.not_before = time.time() + done.wait_min * 60 if done.wait_min else 0
        else:
            self.state = DONE
        save(self)

    def failed(self, why: str = "") -> None:
        self._must(RUNNING)
        self._note("failed", "" if looks_secret(why) else _clean(why))
        self.state = STOPPED
        save(self)

    def retry(self) -> None:
        """Take a stopped shift again, at the command that failed."""
        self._must(STOPPED)
        self._note("retried")
        self.state, self.given = RUNNING, False
        save(self)

    def give_up(self) -> None:
        self._note("given up")
        self.state = GIVEN_UP
        save(self)

    def _must(self, state: str) -> None:
        if self.state != state:
            raise StoreError(t("the shift is stopped: hub shift retry takes it again at {step}", step=self.current.id)
                             if self.state == STOPPED else t("the shift is not stopped"))


def _folder() -> Path:
    return hub_home() / "shifts"


def _current() -> Path:
    return _folder() / "current.json"


def save(run: Run) -> None:
    folder = _folder()
    folder.mkdir(parents=True, exist_ok=True)
    body = json.dumps({"v": RUN_V, "id": run.shift.id, "title": run.shift.title, "file": str(run.shift.file),
                       "sha256": run.shift.hash, "started": run.started, "state": run.state, "step": run.step,
                       "command": run.command, "given": run.given, "not_before": run.not_before, "log": run.log},
                      ensure_ascii=False, indent=1) + "\n"
    draft = folder / f"current.{os.getpid()}.tmp"
    try:
        draft.write_text(body, encoding="utf-8")
        os.replace(draft, _current())
    finally:
        draft.unlink(missing_ok=True)
    if run.state in (DONE, GIVEN_UP):
        stamp = datetime.fromtimestamp(run.started).strftime("%Y%m%d-%H%M%S")
        os.replace(_current(), folder / f"{stamp}-{_slug(run.shift.id) or 'shift'}.json")


def is_open() -> bool:
    return _current().is_file()


def current() -> Run | None:
    """The shift being played, or None. StoreError when its sheet is no longer the one that was started."""
    try:
        kept = json.loads(_current().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as exc:
        raise StoreError(f"{_current()}: {exc}") from exc
    if not isinstance(kept, dict) or kept.get("v") != RUN_V:
        raise StoreError(t("{file} was written by another version of the hub", file=_current()))
    try:
        run = Run(load(kept["file"]), float(kept["started"]), int(kept["step"]), int(kept["command"]), bool(kept["given"]),
                  str(kept["state"]), float(kept["not_before"]), list(kept["log"]))
        same = run.shift.hash == kept["sha256"]
        if same:
            _ = run.current
    except (KeyError, TypeError, ValueError, IndexError) as exc:
        raise StoreError(f"{_current()}: {exc!r}") from exc
    if not same:
        raise StoreError(t("the sheet of « {title} » changed since you started it: read it again, then hub shift quit "
                           "and hub shift start", title=run.shift.title))
    return run


def forget() -> bool:
    """Set the run aside even when its sheet changed or is gone."""
    if not is_open():
        return False
    os.replace(_current(), _folder() / f"{datetime.now():%Y%m%d-%H%M%S}-set-aside.json")
    return True


def start(shift: Shift) -> Run:
    if is_open():
        raise StoreError(t("a shift is already open: hub shift shows it, hub shift quit ends it"))
    run = Run(shift, time.time())
    save(run)
    return run
