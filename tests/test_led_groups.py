"""The shift being played and the task of the focus session, above the recipes of Ctrl+G. Every name is made up."""

import json
import time

import pytest
from test_shift import answers, front, started  # noqa: F401 (fixtures)

from shell_hub import groups, picker, shift
from shell_hub.cli import main
from shell_hub.store import load


@pytest.fixture
def session(hub_home, tmp_path, monkeypatch):
    """A focus session of 18 minutes on a door, with one command and one question in prose."""
    home = tmp_path / "focus"
    home.mkdir()
    monkeypatch.setenv("FOCUS_CONNECTOR_HOME", str(home))
    ends = (time.time() + 18 * 60) * 1000
    (home / "lease.json").write_text(json.dumps(
        {"v": 1, "lease": {"task_id": "t1", "state": "running", "ends_at_ms": ends}}), encoding="utf-8")
    entries = [{"id": "ddr-colour", "kind": "decision", "title": "Which colour?", "minutes": 2,
                "how": "brain decision answer ddr-colour <option>"},
               {"id": "spec-door:3", "kind": "decision", "title": "Which size?", "how": "answer in spec-door"}, {"kind": "odd"}]
    (home / "snapshot.json").write_text(json.dumps(
        {"v": 1, "refs": {}, "tasks": [{"task_id": "t1", "title": "Paint the door", "external_ref": "brain:house:wi-paint-door",
                                        "brain_entry": {"entries": entries}}]}), encoding="utf-8")


@pytest.fixture(autouse=True)
def no_focus_here(tmp_path, monkeypatch):
    monkeypatch.setenv("FOCUS_CONNECTOR_HOME", str(tmp_path / "nowhere"))


def drawn():
    above, failed = groups.read("bash", load())
    assert failed == []
    state = picker.Picker(load(), "bash", groups=above)
    return state, "\n".join(picker.frame(state, width=140))


def test_the_focus_task_comes_first_and_the_selection_stays_on_a_recipe(session):
    state, text = drawn()
    assert "FOCUS · Paint the door · 18 min" in text and "Which colour?" in text and "Which size?" not in text
    assert state.current().id in {r.id for r in load()}


def test_a_command_of_the_focus_task_goes_on_the_line(session, monkeypatch, capsys):
    monkeypatch.setenv("HUB_PICKER", "list")
    typed = iter(["1", "blue"])
    monkeypatch.setattr("shell_hub.commands.pick.Tty.ask", lambda self, prompt: next(typed))
    capsys.readouterr()
    assert main(["pick", "--shell", "bash", "--query", ""]) == 0
    assert capsys.readouterr().out == "brain --project house decision answer ddr-colour blue\n"


def test_the_shift_leads_and_is_selected(started, session):  # noqa: F811
    state, text = drawn()
    assert text.index("SHIFT · Move the lab's database · 1/3") < text.index("FOCUS")
    assert state.current().id == "shift-next" and "  echo look" in text
    state.key("l")
    assert state.current().id != "shift-next"


def test_a_shift_played_by_ctrl_g(started, answers, monkeypatch, capsys):  # noqa: F811
    monkeypatch.setenv("HUB_PICKER", "list")
    monkeypatch.setattr("shell_hub.commands.pick.Tty.ask", lambda self, prompt: answers.pop(0) if answers else None)

    def pick(*typed):
        answers[:] = typed
        capsys.readouterr()
        return main(["pick", "--shell", "bash", "--query", ""]), capsys.readouterr().out

    assert pick("1") == (0, "echo look\n")
    code, out = pick("1", "y")
    assert code == 0 and "cp a b\ncp c d\n" in out
    assert pick("1", "n", "no space left") == (1, "")
    assert shift.current().state == shift.STOPPED
    assert pick("1") == (1, "")
    assert "Stopped at Block 1" in drawn()[1]


def test_a_sheet_that_changed_is_said_in_the_list(started):  # noqa: F811
    started.write_text("other", encoding="utf-8")
    assert "The shift cannot go on" in drawn()[1]
