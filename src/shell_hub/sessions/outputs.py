"""The commands of the sessions, their exit code and what they wrote, in one SQLite file of this computer.

The file is in the folder of the sessions, that only the user can read, and not in ~/.hub, that `hub sync` publishes.
What is older than the retention time is erased, and so are the oldest outputs once the file holds too much.
"""

from __future__ import annotations

import os
import sqlite3
import time
import unicodedata
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from ..errors import StoreError
from ..messages import t
from .private import HIDDEN

DAY = 86400
KEEP_DAYS = 30.0
MAX_CHARACTERS = 200_000_000  # of output, all sessions together

# The small columns come first: listing the commands does not read their outputs.
_TABLE = """
create table if not exists commands (
    id integer primary key autoincrement,
    session text not null, session_id text not null, command text not null, folder text not null,
    started real not null, ended real, code integer, closed integer not null default 0,
    lines integer not null default 0, hidden integer not null default 0, lost integer not null default 0,
    head integer not null default 0, size integer not null default 0,
    output text not null default '', folded text);
create index if not exists by_start on commands (started);
create table if not exists ran_by (id integer primary key, agent text not null);
create trigger if not exists forget_agent after delete on commands begin delete from ran_by where id = old.id; end;
"""
# The agents have a table of their own: a column added to a file that exists would come after its outputs.
_COLUMNS = ("id, session, session_id, command, folder, started, ended, code, closed, lines, hidden, lost, head, "
            "coalesce(agent, '')")
_FROM = "commands left join ran_by using (id)"


@dataclass
class Done:
    """One command. `ended` is None while it runs; `code` stays None when the session ended before the command."""

    id: int
    session: str
    session_id: str
    command: str
    folder: str
    started: float
    ended: float | None
    code: int | None
    closed: int
    lines: int
    hidden: int
    lost: int
    head: int
    agent: str = ""  # who ran it, "" for the person


def outputs_file() -> Path:
    if not (os.environ.get("HUB_SESSIONS") or os.environ.get("LOCALAPPDATA")):
        raise StoreError(t("hub sessions is for Windows; on Linux and macOS, tmux does this"))
    from .places import sessions_dir

    return sessions_dir() / "records" / "outputs.db"


def keep_days() -> float:
    """How long an output is kept. 0 keeps nothing."""
    text = os.environ.get("HUB_OUTPUT_DAYS", "").strip()
    if not text:
        return KEEP_DAYS
    try:
        days = float(text)
    except ValueError:
        days = -1.0
    if not 0 <= days < 100_000:
        raise StoreError(t("HUB_OUTPUT_DAYS is {text}: it takes a number of days, 0 to keep nothing", text=text))
    return days


def norm(text: str) -> str:
    """Lowercase, accents removed. As in search.py, which needs PyYAML: the process of a session does without it."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).lower()


def folded(text: str) -> str | None:
    """The text as it is searched, without case and accents; None when SQLite can work it out."""
    return None if text.isascii() else norm(text)


class Outputs:
    def __init__(self, path: Path, patience: float = 5):
        """`patience`: seconds to wait for another program that writes in the file."""
        self.path, self._patience = path, patience
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            os.close(os.open(path, os.O_CREAT | os.O_WRONLY, 0o600))
        self._db = sqlite3.connect(path, timeout=patience, isolation_level=None)
        try:
            self._prepare()
        except sqlite3.Error:
            self._db.close()
            raise

    def _prepare(self) -> None:
        """SQLite does not wait, whatever its timeout, when two processes set the journal of a new file at once."""
        deadline = time.monotonic() + max(10, self._patience)
        while True:
            try:
                self._db.execute("pragma auto_vacuum = incremental")  # before the first table
                self._db.execute("pragma journal_mode = wal")
                self._db.execute("pragma secure_delete = on")  # what is erased is overwritten, not only unlinked
                self._db.executescript(_TABLE)
                return
            except sqlite3.OperationalError as exc:
                if "locked" not in str(exc) or time.monotonic() > deadline:
                    raise
                time.sleep(0.02)

    def close(self) -> None:
        self._db.close()

    @contextmanager
    def _at_once(self) -> Iterator[None]:
        self._db.execute("begin immediate")
        try:
            yield
        except BaseException:
            self._db.execute("rollback")
            raise
        self._db.execute("commit")

    # --- Written by the sessions ---

    def start(self, session: str, session_id: str, command: str, folder: str, started: float,
              agent: str = "") -> int:
        with self._at_once():
            number = self._db.execute(
                "insert into commands (session, session_id, command, folder, started) values (?, ?, ?, ?, ?)",
                (session, session_id, command, folder, started)).lastrowid
            assert number is not None
            if agent:
                self._db.execute("insert into ran_by (id, agent) values (?, ?)", (number, agent))
        return number

    def write(self, number: int, lines: list[str], hidden: int = 0, lost: int = 0, head: int = 0) -> None:
        text = "\n".join(lines)
        self._db.execute(
            "update commands set output = ?, folded = ?, lines = ?, hidden = ?, lost = ?, head = ?, size = ? "
            "where id = ?", (text, folded(text), len(lines), hidden, lost, head, len(text), number))

    def finish(self, number: int, ended: float, code: int | None) -> None:
        self._db.execute("update commands set ended = ?, code = ? where id = ?", (ended, code, number))

    def close_session(self, session_id: str) -> None:
        """No command of this session runs any more."""
        self._db.execute("update commands set closed = 1 where session_id = ?", (session_id,))

    def rename(self, session_id: str, name: str) -> None:
        self._db.execute("update commands set session = ? where session_id = ?", (name, session_id))

    # --- Erased ---

    def purge(self, days: float, now: float | None = None, most: int = MAX_CHARACTERS) -> int:
        """Erase what is too old, then the oldest while there is too much. How many commands were erased."""
        limit = (time.time() if now is None else now) - days * DAY
        with self._at_once():
            erased = self._db.execute("delete from commands where coalesce(ended, started) < ?", (limit,)).rowcount
            total = 0
            for number, size in self._db.execute("select id, size from commands order by id desc").fetchall():
                total += size
                if total > most:
                    erased += self._db.execute("delete from commands where id <= ?", (number,)).rowcount
                    break
        if erased:
            self._shrink()
        return erased

    def forget(self, number: int | None = None) -> int:
        """Erase one command, or all of them."""
        if number is None:
            erased = self._db.execute("delete from commands").rowcount
        else:
            erased = self._db.execute("delete from commands where id = ?", (number,)).rowcount
        if erased:
            self._shrink()
        return erased

    def _shrink(self) -> None:
        self._db.execute("pragma incremental_vacuum").fetchall()
        self._db.execute("pragma wal_checkpoint(truncate)").fetchall()  # the journal held the erased text too

    # --- Read ---

    def find(self, words: str = "", *, session: str | None = None, since: float | None = None, failed: bool = False,
             agents: bool | None = None, limit: int = 20) -> list[Done]:
        """The latest commands whose text or output holds every word, latest first.

        `agents`: only theirs, or only those of the person; None for all.
        """
        where: list[str] = ["1"]
        values: list[object] = []
        for word in norm(words).split():
            word = word.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            where.append("(hub_norm(command) like ? escape '\\' or coalesce(folded, output) like ? escape '\\')")
            values += [f"%{word}%"] * 2
        if session:
            where.append("session = ?")
            values.append(session)
        if since is not None:
            where.append("started >= ?")
            values.append(since)
        if failed:
            where.append("code <> 0")
        if agents is not None:
            where.append(f"agent is {'not ' if agents else ''}null")
        self._db.create_function("hub_norm", 1, norm, deterministic=True)
        rows = self._db.execute(
            f"select {_COLUMNS} from {_FROM} where {' and '.join(where)} order by id desc limit ?", (*values, limit))
        return [Done(*row) for row in rows.fetchall()]

    def get(self, number: int | None = None, agents: bool = False) -> Done | None:
        """One command, or the last one that ended: of the person, or of the agents."""
        last = f"ended is not null and agent is {'not ' if agents else ''}null order by id desc limit 1"
        which = last if number is None else "id = ?"
        row = self._db.execute(f"select {_COLUMNS} from {_FROM} where {which}",
                               () if number is None else (number,)).fetchone()
        return Done(*row) if row else None

    def lines(self, number: int) -> list[str]:
        row = self._db.execute("select lines, output from commands where id = ?", (number,)).fetchone()
        return row[1].split("\n") if row and row[0] else []


def matching(lines: list[str], words: str, most: int = 3) -> tuple[list[tuple[int, str]], int]:
    """The best lines for these words, as (number from 1, line) in their order, and how many others hold one."""
    wanted = norm(words).split()
    found = []
    for i, line in enumerate(lines, 1):
        if line == HIDDEN:
            continue
        text = norm(line)
        count = sum(word in text for word in wanted)
        if count:
            found.append((-count, i, line))
    best = sorted(found)[:most]
    return sorted((i, line) for _, i, line in best), len(found) - len(best)
