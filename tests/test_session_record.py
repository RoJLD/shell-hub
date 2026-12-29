"""What a session leaves behind it: each command, its exit code, its output, and no secret."""

import base64
import sqlite3
import threading
import time
from contextlib import closing

import pytest

from shell_hub.sessions import private, record
from shell_hub.sessions.outputs import Outputs, matching
from shell_hub.sessions.private import HIDDEN
from shell_hub.sessions.record import Recorder
from shell_hub.store import StoreError

TOKEN = "ghp_" + "a1B2" * 9


MARK = "0f" * 16


def end(code=0):
    return f"\x1b]133;D;{code};aid={MARK}\x07"


def begun(*command):
    """The same, while it runs."""
    return run(*command)[:-len(end())]


def run(command, output="", code=0, folder=None):
    """What the console draws for one command, marks included."""
    typed = base64.b64encode(command.encode()).decode()
    text = f"\x1b]7733;{MARK};{base64.b64encode(folder.encode()).decode()};\x07" if folder else ""
    text += f"$ \r\n\x1b]7734;{MARK};b;{typed}\x07\x1b]133;C;aid={MARK}\x07"
    text += output.replace("\n", "\r\n") + end(code)
    return text.encode()


@pytest.fixture
def path(tmp_path):
    return tmp_path / "records" / "outputs.db"


@pytest.fixture
def recorded(path):
    """Record these pieces as one session, and open what was kept."""
    opened = []

    def record_all(*pieces, name="work", code=None, size=(80, 24)):
        recorder = Recorder(name, f"{name}-1", ["pwsh"], *size, MARK, path=path)
        for piece in pieces:
            recorder.feed(piece)
        recorder.close(code)
        assert not recorder._thread.is_alive()
        opened.append(Outputs(path))
        return opened[-1]

    yield record_all
    for outputs in opened:
        outputs.close()


def test_each_command_with_its_code_and_its_output(recorded):
    outputs = recorded(run("echo hi; ls C:\\x", "hi\n", folder="C:\\work"), run("npm test", "3 failed\n", 1))
    last, first = outputs.find()
    assert (first.command, first.code, first.folder, first.session) == ("echo hi; ls C:\\x", 0, "C:\\work", "work")
    assert (last.command, last.code, last.closed) == ("npm test", 1, 1)
    assert outputs.lines(first.id) == ["hi"]
    assert outputs.lines(last.id) == ["3 failed"]
    assert first.started <= first.ended <= last.ended


def test_a_command_on_several_lines(recorded):
    outputs = recorded(run("for i in 1 2\ndo echo $i\ndone", "1\n2\n"))
    assert outputs.find()[0].command == "for i in 1 2\ndo echo $i\ndone"


def test_marks_of_others_do_not_count(recorded):
    """A profile may send the marks of its terminal; so may a file shown with cat."""
    outputs = recorded(run("cat log", "a\n\x1b]133;D;5\x07\x1b]133;C\x07b\n"))
    [only] = outputs.find()
    assert only.code == 0 and outputs.lines(only.id) == ["a", "b"]


def test_a_session_that_ends_during_a_command(recorded):
    outputs = recorded(begun("exit 3"), code=3)
    [only] = outputs.find()
    assert (only.code, only.closed) == (3, 1)


def test_what_starts_with_a_space_is_not_kept(recorded):
    assert recorded(run(" secret stuff", "x\n"), run("hub output npm", "x\n")).find() == []


@pytest.mark.parametrize("line, spaces, kept", [
    ("$ ls -la", 1, True), ("$  ls -la", 1, False), ("me@pc:~$ ls -la", 1, True), (">ls -la", 0, True),
    ("$ ls -lah", 1, False),
])
def test_a_line_bash_left_out_of_its_history(recorded, line, spaces, kept):
    """The same as the one before, or typed after a space so as not to be remembered?"""
    said = f"\x1b]7734;{MARK};n;{spaces};ls -la\x07\x1b]133;C;aid={MARK}\x07x\r\n{end()}"
    outputs = recorded(f"{line}\r\n{said}".encode())
    assert [done.command for done in outputs.find()] == (["ls -la"] if kept else [])


def test_a_renamed_session_takes_its_commands_along(path):
    recorder = Recorder("work", "1", ["pwsh"], 80, 24, MARK, path=path)
    recorder.feed(run("ls"))
    recorder.rename("play")
    recorder.feed(run("cd"))
    recorder.close(0)
    outputs = Outputs(path)
    assert [done.session for done in outputs.find()] == ["play", "play"]
    outputs.close()


def test_a_pasted_sequence_is_not_kept(recorded):
    outputs = recorded(run("echo a\x1b[31mb\x07"))
    assert outputs.find()[0].command == "echo a[31mb"


def test_no_secret_reaches_the_disk(recorded, path):
    outputs = recorded(
        run("env", f"HOME=/x\nGITHUB_TOKEN={TOKEN}\nSHELL=sh\n"),
        run(f"export T={TOKEN}", "done\n"),
        run("gh auth token", "abcdefgh12345\n"),
        run("cat id_x", "a\n-----BEGIN OPENSSH PRIVATE KEY-----\nb3BlbnNz\nxyzxyz\n"
                        "-----END OPENSSH PRIVATE KEY-----\nz\n"),
        # wider than the window
        run("echo long", "x" * 60 + f" {TOKEN}\n"),
    )
    long, key, shown, typed, env = outputs.find()
    assert outputs.lines(env.id) == ["HOME=/x", HIDDEN, "SHELL=sh"] and env.hidden == 1
    assert typed.command == HIDDEN and outputs.lines(typed.id) == [HIDDEN]
    assert outputs.lines(shown.id) == [HIDDEN]
    assert outputs.lines(key.id) == ["a", HIDDEN, "z"] and key.hidden == 4
    assert outputs.lines(long.id) == [HIDDEN]
    outputs.close()
    kept = b"".join(file.read_bytes() for file in path.parent.iterdir())
    for secret in (TOKEN[:12], "abcdefgh12345", "b3BlbnNz"):
        assert secret.encode() not in kept


def test_a_command_that_goes_on_is_already_kept(path, monkeypatch):
    monkeypatch.setattr(record, "EVERY", 0.05)
    recorder = Recorder("work", "1", ["pwsh"], 80, 24, MARK, path=path)
    recorder.feed(begun("npm run dev", f"ready on port 3000\nmore\n{TOKEN[:9]}"))
    deadline = time.monotonic() + 10
    outputs = None
    while time.monotonic() < deadline:
        if path.exists():
            outputs = outputs or Outputs(path)
            found = outputs.find("3000")
            if found:
                break
        time.sleep(0.02)
    assert found[0].ended is None and found[0].code is None
    assert outputs.lines(found[0].id) == ["ready on port 3000", "more"]  # not the line half drawn
    recorder.close(None)
    outputs.close()


def test_a_record_that_fails_does_not_stop_the_session(tmp_path, capsys):
    (tmp_path / "records").write_text("a file where the folder should be")
    recorder = Recorder("work", "1", ["pwsh"], 80, 24, MARK, path=tmp_path / "records" / "outputs.db")
    for _ in range(100):
        recorder.feed(run("ls", "x\n"))
        recorder.resize(90, 20)
    recorder.close(0)


def test_nothing_is_kept_when_asked(path, monkeypatch):
    monkeypatch.setenv("HUB_OUTPUT_DAYS", "0")
    recorder = Recorder("work", "1", ["pwsh"], 80, 24, MARK, path=path)
    recorder.feed(run("ls", "x\n"))
    recorder.close(0)
    assert not path.exists()
    monkeypatch.setenv("HUB_OUTPUT_DAYS", "a week")
    with pytest.raises(StoreError, match="number of days"):
        Recorder("work", "1", ["pwsh"], 80, 24, MARK, path=path)


# --- Kept for a time ---


@pytest.fixture
def outputs(path):
    opened = Outputs(path)
    yield opened
    opened.close()


def put(outputs, command, lines, at, code=0, session="work"):
    number = outputs.start(session, f"{session}-1", command, "", at)
    outputs.write(number, lines)
    outputs.finish(number, at + 1, code)
    return number


def test_what_is_old_is_erased_from_the_file(outputs, path):
    now = time.time()
    put(outputs, "old", ["findme-old"] * 500, now - 40 * 86400)
    new = put(outputs, "new", ["findme-new"], now)
    assert outputs.purge(30) == 1
    assert [done.id for done in outputs.find()] == [new]
    assert b"findme-old" not in b"".join(file.read_bytes() for file in path.parent.iterdir())


def test_the_oldest_leave_when_there_is_too_much(outputs):
    now = time.time()
    numbers = [put(outputs, "x", ["y" * 100], now) for _ in range(10)]
    assert outputs.purge(30, most=350) == 7
    assert [done.id for done in outputs.find()] == numbers[:6:-1]


def test_forget(outputs):
    first, second = (put(outputs, "x", ["y"], time.time()) for _ in range(2))
    assert outputs.forget(first) == 1 and outputs.forget(first) == 0
    assert [done.id for done in outputs.find()] == [second]
    assert outputs.forget() == 1 and outputs.find() == []


# --- Searched ---


def test_search(outputs):
    now = time.time()
    tests = put(outputs, "npm test", ["Échec : délai dépassé", "100% done"], now - 10 * 86400, code=1)
    build = put(outputs, "cargo build", ["error: file_name not found"], now, session="other")

    def found(words="", **options):
        return [done.id for done in outputs.find(words, **options)]

    assert found("echec DELAI") == [tests]
    assert found("npm échec") == [tests]  # one word in the command, one in the output
    assert found("ERROR") == [build]
    assert found("100%") == [tests] and found("100_") == []
    assert found("file_name") == [build]
    assert found(failed=True) == [tests]
    assert found(session="other") == [build]
    assert found(since=now - 86400) == [build]
    assert found(limit=1) == [build]
    assert outputs.get().id == build and outputs.get(tests).code == 1 and outputs.get(999) is None


def test_the_lines_that_match_best_come_first():
    lines = ["port", "the port 3000", HIDDEN, "nothing", "Port 80", "3000 on port", "port"]
    assert matching(lines, "port 3000", 2) == ([(2, "the port 3000"), (6, "3000 on port")], 3)


def test_sessions_that_start_at_the_same_moment(tmp_path, capsys):
    """Each makes the file ready: none may give up because another is doing it."""
    for i in range(40):
        path = tmp_path / str(i) / "outputs.db"
        recorders = [Recorder(f"s{j}", str(j), ["pwsh"], 80, 24, MARK, path=path) for j in range(6)]
        for recorder in recorders:
            recorder.feed(run("ls", "a\n"))
        for recorder in recorders:
            recorder.close(0)
            recorder._thread.join(20)
        outputs = Outputs(path)
        assert len(outputs.find()) == 6
        outputs.close()
    assert capsys.readouterr().err == ""


def test_two_sessions_write_at_the_same_time(path):
    recorders = [Recorder(f"s{i}", str(i), ["pwsh"], 80, 24, MARK, path=path) for i in range(4)]
    for recorder in recorders:
        for i in range(25):
            recorder.feed(run(f"command {i}", "out\n" * 50))
    for recorder in recorders:
        recorder.close(0)
        recorder._thread.join(20)
    outputs = Outputs(path)
    assert len(outputs.find(limit=1000)) == 100
    outputs.close()
    with sqlite3.connect(path) as db:
        assert db.execute("pragma integrity_check").fetchone() == ("ok",)


def wait_until(true, seconds=20):
    deadline = time.monotonic() + seconds
    while not true():
        assert time.monotonic() < deadline, "it never happened"
        time.sleep(0.02)


def hold(path, seconds):
    """Another program writes in the file, and takes its time."""
    db = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
    db.execute("begin immediate")

    def let_go():
        db.execute("rollback")
        db.close()

    timer = threading.Timer(seconds, let_go)
    timer.start()
    return timer


def already_recording(path):
    """Past its start, which has a patience of its own."""
    recorder = Recorder("s", "1", ["pwsh"], 80, 24, MARK, path=path)
    recorder.feed(run("first"))
    with closing(Outputs(path)) as outputs:
        wait_until(lambda: [done.ended for done in outputs.find()] not in ([], [None]))
    return recorder


def test_a_file_held_for_long_is_waited_for(path, capsys):
    recorder = already_recording(path)
    timer = hold(path, 6)  # longer than SQLite waits by itself
    recorder.feed(run("ls", "a\n"))
    timer.join()
    recorder.close(0)
    recorder._thread.join(20)
    with closing(Outputs(path)) as outputs:
        assert [done.command for done in outputs.find()] == ["ls", "first"]
    assert capsys.readouterr().err == ""


def test_a_refused_write_loses_one_command_not_the_session(path, monkeypatch, capsys):
    monkeypatch.setattr(record, "PATIENCE", 0.2)
    recorder = already_recording(path)
    timer = hold(path, 60)
    recorder.feed(run("lost", "a\n"))
    said = []
    wait_until(lambda: said.append(capsys.readouterr().err) or "in start" in "".join(said))
    timer.cancel()
    timer.function()
    recorder.feed(run("kept", "b\n"))
    recorder.close(0)
    recorder._thread.join(20)
    with closing(Outputs(path)) as outputs:
        assert [done.command for done in outputs.find()] == ["kept", "first"]
        assert outputs.lines(outputs.find()[0].id) == ["b"]


# --- The filter ---


@pytest.mark.parametrize("line", [
    "GITHUB_TOKEN                   abcdef123456",
    "DB_PASS=hunter22hunter",
    '  "password": "hunter22",',
    "Password: abc",
    "Contenu de la clé            : monwifi12",
    "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08",
    "x" * 9000 + " " + TOKEN + " " + "y" * 9000,
])
def test_lines_left_out(line):
    assert private.hide(["before", line, "after"]) == (["before", HIDDEN, "after"], 1)


@pytest.mark.parametrize("line", [
    "commit 356a192b7913b04c54574d18c28d46e6395428ab",
    "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08  setup.exe",
    "Digest: sha256:9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08",
    "SHA256          9F86D081884C7D659A2FEAA0C55AD015A3BF4F1B2B0B822CD15D6C15B0F00A08       C:\\setup.exe",
    "Enter password:",
    "tests/test_token.py::test_ok PASSED",
    "PATH=/usr/bin:/bin",
])
def test_lines_kept(line):
    assert private.hide([line]) == ([line], 0)


def test_a_secret_cut_at_the_edge_of_the_window():
    line = "x " * 20 + TOKEN
    assert private.hide([line[:60], line[60:], "after"], 60) == ([HIDDEN, "after"], 2)


@pytest.mark.parametrize("command, secret", [
    ("cat .env", True), ("Get-Content ~\\.aws\\credentials", True), ("type C:\\keys\\me.pem", True),
    ("kubectl get secret db -o yaml", True), ("az account get-access-token", True), ("openssl rand -hex 32", True),
    ("pass show mail", True), ("cat .env.example", False), ("ls -la .env", False), ("kubectl get pods", False),
    ("git log", False), ("echo tests pass now", False), ("cat keyboard.md", False), ("npm run build", False),
])
def test_commands_made_to_show_a_secret(command, secret):
    assert private.shows_secrets(command) is secret


def test_an_old_console_that_says_the_start_before_the_line(recorded):
    """As seen once on Windows Server 2022: the marks came before what was typed, and its end of line."""
    typed = base64.b64encode(b"cmd /c 'echo a6& echo b6'").decode()
    outputs = recorded(
        f"PS D:\\> \x1b]7734;{MARK};b;{typed}\x07\x1b]133;C;aid={MARK}\x07"
        "\x1b[36m\x1b[93mcmd \x1b[m/c \x1b[36m'echo a6& echo b6'\r\n\x1b[?25h\x1b[ma6\r\nb6\r\n".encode()
        + end().encode())
    assert outputs.lines(outputs.find()[0].id) == ["a6", "b6"]
