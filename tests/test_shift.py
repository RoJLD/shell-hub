"""A shift played from its sheet: read in the Brain's format, one command at a time, stopped at the first failure.
Every name in the sheets is made up."""

import hashlib
import json

import pytest
import yaml

from shell_hub import shift
from shell_hub.cli import main
from shell_hub.errors import StoreError

SHEET = """\
# Move the lab's database

Who: nobody, this is above the blocks

## Block 0 — look, change nothing

Exécutant : Ada, depuis lab-pc

```sh
echo look
```

**Attendu** : the word look

## Block 1: copy (about 15 min)

```bash
# Expected (within 2 min): 2 files copied
cp a b
cp c d
```

Then read it back:

```bash
ls b
```

Expected:

```
b
d
```

```
some output, not a command
```

### Notes

More prose of block 1.

## Block 2 (the proof)

Unplug the old disk. Expected: its light is off

Proof: its light is off

### Block back-1: put the old disk back

```bash
echo back
```
"""


def data(**over):
    return {"v": 1, "id": "lab-db-move", "title": "Move the lab's database", "class": "heavy", "requires": ["ada"],
            "touches": ["lab-db"], "watch_h": 0, "after": [], "forbidden": [],
            "steps": [{"id": "block-0", "min": None, "stop": True}, {"id": "block-1", "min": 15, "stop": False},
                      {"id": "block-2", "min": 5, "stop": True}],
            "outside": ["Block back-1"], "conditions": [{"human": "the backup is there"}], "frozen": [], "act": None,
            "repo": None, **over}


def front(folder, sheet=SHEET, **over):
    file = folder / "sheet.md"
    file.write_bytes(f"---\n{yaml.safe_dump(data(**over))}---\n{sheet}".encode())
    return file


@pytest.fixture
def answers(monkeypatch):
    """What the person types, in order."""
    waiting = []
    monkeypatch.setattr("shell_hub.commands.shift.Tty.ask", lambda self, prompt: waiting.pop(0) if waiting else None)
    return waiting


@pytest.fixture
def started(hub_home, answers, tmp_path):
    file = front(tmp_path)
    answers += ["y"] * 3
    assert main(["shift", "start", str(file)]) == 0
    assert not answers
    return file


def give(capsys, code=0):
    capsys.readouterr()
    assert main(["shift", "next", "--shell", "bash"]) == code
    return capsys.readouterr()


def test_the_sheet_gives_commands_proofs_and_who(tmp_path):
    found = shift.load(front(tmp_path))
    look, copy, light = found.steps
    assert (look.who, look.commands) == ("Ada, depuis lab-pc", [shift.Command("bash", "echo look", "the word look")])
    assert [c.expected for c in copy.commands] == ["2 files copied", "b ⏎ d"]
    assert copy.commands[0].text.endswith("cp a b\ncp c d") and copy.unread == 1
    assert (light.commands, light.expected) == ([], "its light is off")
    assert found.back == ["Block back-1: put the old disk back"] and found.heavy


def test_a_shift_played_to_its_end(started, answers, capsys, tmp_path):
    assert give(capsys).out == "echo look\n"
    answers += ["y"]
    second = give(capsys)
    assert "cp a b\ncp c d\n" in second.out and "2 files copied" in second.err
    answers += ["o"]
    assert give(capsys).out == "ls b\n"
    answers += ["y", "y"]  # the files, then the light of the block that has no command
    last = give(capsys, code=1)
    assert last.out == "" and "over" in last.err
    assert shift.current() is None
    kept = json.loads(next((tmp_path / "shifts").glob("*-lab-db-move.json")).read_text(encoding="utf-8"))
    assert kept["state"] == "done" and [x["said"] for x in kept["log"]] == ["given", "proved"] * 4
    assert "echo look" not in json.dumps(kept)


def test_the_first_no_stops_it_and_nothing_more_is_given(started, answers, capsys):
    give(capsys)
    answers += ["n", "it said lock"]
    stopped = give(capsys, code=1)
    assert stopped.out == "" and "stopped at Block 0" in stopped.err and "Block back-1" in stopped.err
    assert give(capsys, code=1).out == ""
    main(["shift"])
    assert "it said lock" in capsys.readouterr().out
    assert main(["shift", "retry"]) == 0
    assert give(capsys).out == "echo look\n"


def test_no_answer_passes_nothing(started, answers, capsys):
    give(capsys)
    for typed in ([], [""], ["maybe", "x", "?"]):
        answers[:] = typed
        assert give(capsys, code=1).out == ""
    assert (shift.current().step, shift.current().state) == (0, "running")


def test_a_command_never_given_cannot_be_proved(started):
    with pytest.raises(StoreError, match="nothing was given"):
        shift.current().proved()


def test_a_sheet_that_changes_stops_everything(started, capsys):
    started.write_bytes(started.read_bytes().replace(b"echo look", b"echo other"))
    assert "changed since you started" in give(capsys, code=2).err
    assert main(["shift", "quit"]) == 0
    assert not shift.is_open()


def test_a_command_for_another_shell_is_not_given(started, capsys):
    capsys.readouterr()
    assert main(["shift", "next", "--shell", "pwsh"]) == 1
    seen = capsys.readouterr()
    assert seen.out == "" and "written for bash" in seen.err
    assert not shift.current().given


def test_a_start_needs_every_yes(hub_home, answers, tmp_path):
    answers += ["y", "n"]
    assert main(["shift", "start", str(front(tmp_path))]) == 1
    assert not shift.is_open()


def test_only_one_at_a_time(started):
    assert main(["shift", "start", str(started)]) == 2


def test_the_wait_the_sheet_asks_for(hub_home, answers, tmp_path, capsys, monkeypatch):
    steps = data()["steps"]
    shift.start(shift.load(front(tmp_path, steps=[{**steps[0], "wait_min": 10}, *steps[1:]])))
    now = shift.time.time()
    monkeypatch.setattr(shift.time, "time", lambda: now)  # a clock that stands still, as Windows' does for 15 ms
    give(capsys)
    answers += ["y"]
    assert "wait 10 min" in give(capsys, code=1).err
    monkeypatch.setattr(shift.time, "time", lambda: now + 601)
    assert "cp a b" in give(capsys).out


@pytest.mark.parametrize("hours, clock, inside", [("02:30-05:30", "02:30", True), ("02:30-05:30", "05:30", False),
                                                  ("22:00-06:00", "23:10", True), ("22:00-06:00", "05:59", True),
                                                  ("22:00-06:00", "12:00", False)])
def test_forbidden_hours(tmp_path, hours, clock, inside):
    from datetime import datetime, timezone
    found = shift.load(front(tmp_path, forbidden=[hours], tz="UTC"))
    now = datetime.fromisoformat(f"2030-01-02T{clock}:00").replace(tzinfo=timezone.utc).timestamp()
    assert bool(shift.forbidden_now(found, now)) is inside


def beside(folder):
    sheet = SHEET
    (folder / "frozen.md").write_bytes(sheet.encode())
    file = folder / "data.yaml"
    named = {"file": "frozen.md", "sha256": hashlib.sha256(sheet.encode()).hexdigest()}
    file.write_text(yaml.safe_dump(data(sheet=named)), encoding="utf-8")
    return file


def test_a_frozen_sheet_and_its_data_beside_it(tmp_path):
    file = beside(tmp_path)
    assert len(shift.load(file).steps) == 3
    (tmp_path / "frozen.md").write_text("other", encoding="utf-8")
    with pytest.raises(StoreError, match="changed since the shift was frozen"):
        shift.load(file)


@pytest.mark.parametrize("name", ["//host.invalid/x", "\\\\host.invalid\\x", "/etc/hostname", "C:/x", "a\x1b[2J"])
def test_a_path_out_of_reach_is_never_opened(tmp_path, monkeypatch, name):
    file = tmp_path / "data.yaml"
    file.write_text(yaml.safe_dump(data(sheet={"file": name, "sha256": "0" * 64})), encoding="utf-8")
    opened = []
    real = shift._read
    monkeypatch.setattr(shift, "_read", lambda path: opened.append(path) or real(path))
    with pytest.raises(StoreError, match="no relative path"):
        shift.load(file)
    assert opened == [file.resolve()]


@pytest.mark.parametrize("over, sheet, said", [
    ({"v": 2}, SHEET, "is not a shift this hub reads"),
    ({"steps": []}, SHEET, "needs its steps"),
    ({"outside": []}, SHEET, "is no step of the shift"),
    ({}, SHEET.replace("## Block 2 (the proof)", "## Other"), "one heading of its own"),
    ({"conditions": [{"command": "rm -rf /"}]}, SHEET, "neither a probe"),
    ({}, SHEET + "\n```sh\necho", "never closed"),
    ({}, SHEET.replace("echo look", "echo \u202elook"), "does not show"),
    ({}, SHEET.replace("echo look", "echo \x1b[2J"), "does not show"),
])
def test_a_sheet_in_doubt_is_refused(tmp_path, over, sheet, said):
    with pytest.raises(StoreError, match=said):
        shift.load(front(tmp_path, sheet, **over))


def test_a_file_that_is_no_shift(tmp_path, capsys, hub_home):
    (tmp_path / "x.md").write_text("# Hello\n", encoding="utf-8")
    assert main(["shift", "show", str(tmp_path / "x.md")]) == 2
    assert main(["shift", "show", str(tmp_path / "gone.md")]) == 2
    assert "no such file" in capsys.readouterr().err


def test_a_french_sheet_with_crlf(tmp_path):
    sheet = "## Bloc B2 à-blanc (~3 min)\n\n```powershell\nGet-Date\n```\n\nPreuve : la date\n"
    file = front(tmp_path, sheet, block_word="Bloc", outside=[], steps=[{"id": "bloc-b2-a-blanc", "min": 3, "stop": True}])
    file.write_bytes(b"\xef\xbb\xbf" + file.read_bytes().replace(b"\n", b"\r\n"))
    assert shift.load(file).steps[0].commands == [shift.Command("pwsh", "Get-Date", "la date")]
