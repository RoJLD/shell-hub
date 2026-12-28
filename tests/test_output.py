"""hub output: the commands of the sessions, and a search in what they wrote."""

import time

import pytest

from shell_hub.cli import main
from shell_hub.commands import output
from shell_hub.sessions.outputs import Outputs
from shell_hub.sessions.private import HIDDEN


@pytest.fixture
def kept(tmp_path, monkeypatch):
    path = tmp_path / "records" / "outputs.db"
    monkeypatch.setattr(output, "outputs_file", lambda: path)
    monkeypatch.delenv("HUB_OUTPUT_DAYS", raising=False)
    outputs = Outputs(path)
    now = time.time()
    for command, code, lines, folder in (
        ("psql -h db", 2, ["connexion refusée", "port 5432", HIDDEN], "C:\\work"),
        ("npm test", 0, [f"test {i} ok" for i in range(9)], ""),
        (HIDDEN, 0, [HIDDEN], ""),
    ):
        number = outputs.start("work", "1", command, folder, now)
        outputs.write(number, lines)
        outputs.finish(number, now, code)
    outputs.start("other", "2", "npm run dev", "", now)
    outputs.close()
    return path


def test_the_latest_commands(kept, capsys):
    assert main(["output"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert [line.split()[0] for line in lines] == ["1", "2", "3", "4"]
    assert "code 2" in lines[0] and "psql -h db" in lines[0]
    assert "ok" in lines[1] and "running" in lines[3]
    assert "may hold a secret" in lines[2]


def test_a_search_shows_where(kept, capsys):
    assert main(["output", "refusee", "5432"]) == 0
    out = capsys.readouterr().out
    assert "psql" in out and "1: connexion refusée" in out and "2: port 5432" in out and "npm" not in out
    assert main(["output", "test", "ok"]) == 0
    assert "and 6 more lines" in capsys.readouterr().out
    assert main(["output", "nowhere"]) == 1
    assert "nothing matches" in capsys.readouterr().err


def test_filters(kept, capsys):
    assert main(["output", "--failed"]) == 0
    assert "psql" in (out := capsys.readouterr().out) and "npm" not in out
    assert main(["output", "--session", "other", "--since", "1"]) == 0
    assert "npm run dev" in (out := capsys.readouterr().out) and "psql" not in out


def test_one_output_in_full(kept, capsys):
    assert main(["output", "--show", "1"]) == 0
    shown = capsys.readouterr()
    assert shown.out == "connexion refusée\nport 5432\n[left out: it may hold a secret]\n"
    assert "C:\\work" in shown.err
    assert main(["output", "--last"]) == 0
    assert main(["output", "--show", "99"]) == 2
    assert "no command 99" in capsys.readouterr().err


def test_lines_that_were_lost_are_told(kept, capsys):
    outputs = Outputs(kept)
    outputs.write(2, ["first", "last"], lost=70, head=1)
    outputs.close()
    main(["output", "--show", "2"])
    assert capsys.readouterr().out.splitlines() == [
        "first", "[… 70 lines not kept: the output was too long]", "last"]


def test_forget(kept, capsys):
    assert main(["output", "--forget", "psql"]) == 2
    assert main(["output", "--forget", "1"]) == 0
    assert main(["output", "refusee"]) == 1
    assert main(["output", "--forget", "all"]) == 0
    assert "3 commands erased" in capsys.readouterr().out


def test_nothing_kept_yet(kept, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(output, "outputs_file", lambda: tmp_path / "none.db")
    assert main(["output"]) == 1
    assert "nothing kept yet" in capsys.readouterr().err
    assert not (tmp_path / "none.db").exists()


def test_a_long_line_is_shown_where_the_word_is():
    line = "a" * 500 + " needle " + "b" * 500
    shown = output._around(line, "Needle")
    assert "needle" in shown and len(shown) == 162


def test_without_windows(monkeypatch, capsys):
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.delenv("HUB_SESSIONS", raising=False)
    assert main(["output"]) == 2
    assert "for Windows" in capsys.readouterr().err
