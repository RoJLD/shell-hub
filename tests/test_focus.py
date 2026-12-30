"""The task in progress in App Focus, read from files made here: every name in them is made up."""

import json
import os

import pytest

from shell_hub import focus

NOW = 1_900_000_000
ENTRY = {"id": "ddr-colour", "kind": "decision", "title": "Which colour?", "minutes": 2,
         "how": "brain decision answer ddr-colour <option>"}


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("FOCUS_CONNECTOR_HOME", str(tmp_path))
    monkeypatch.delenv("HUB_FOCUS", raising=False)

    def write(lease, task="t1", v=1):
        kept = {"v": v, "revision": 3, "lease": {"task_id": task, **lease} if lease else None, "grants": []}
        (tmp_path / "lease.json").write_text(json.dumps(kept), encoding="utf-8")
        os.utime(tmp_path / "lease.json", (NOW, NOW))
        (tmp_path / "snapshot.json").write_text(json.dumps(
            {"v": 1, "updated_at_ms": 1, "refs": {"t1": "brain:house:wi-paint-door", "gone": "brain:house:wi-roof"},
             "tasks": [{"task_id": "t1", "external_ref": "brain:house:wi-paint-door", "title": "Paint the door",
                        "brain_entry": {"entries": [ENTRY, "odd"]}}]}), encoding="utf-8")
    return write


def running(seconds):
    return {"state": "running", "ends_at_ms": (NOW + seconds) * 1000, "remaining_sec_when_paused": None}


def test_the_task_and_its_entries(app):
    app(running(18 * 60))
    found = focus.current(NOW)
    assert (found.title, found.project, found.item, found.minutes_left) == ("Paint the door", "house", "wi-paint-door", 18)
    assert found.entries == [ENTRY] and not found.paused


@pytest.mark.parametrize("lease, after, seen", [
    (running(60), 60 + focus.LATE - 1, True), (running(60), 60 + focus.LATE + 1, False),
    ({"state": "paused", "remaining_sec_when_paused": 540}, 3600, True),
    ({"state": "paused", "remaining_sec_when_paused": 540}, focus.PAUSED + 1, False),
    ({"state": "completed"}, 0, False), ({"state": "running", "ends_at_ms": None}, 0, False), (None, 0, False),
])
def test_when_a_session_counts(app, lease, after, seen):
    app(lease)
    assert bool(focus.current(NOW + after)) is seen


def test_a_task_that_left_the_queue_keeps_its_item(app):
    app(running(60), task="gone")
    found = focus.current(NOW)
    assert (found.title, found.item, found.entries) == ("wi-roof", "wi-roof", [])


def test_nothing_is_said_when_nothing_is_known(app, tmp_path, monkeypatch):
    app(running(60), task="a-deck")
    assert focus.current(NOW) is None
    app(running(60), v=2)
    assert focus.current(NOW) is None
    app(running(60))
    monkeypatch.setenv("HUB_FOCUS", "off")
    assert focus.current(NOW) is None
    monkeypatch.delenv("HUB_FOCUS")
    (tmp_path / "lease.json").write_text("{", encoding="utf-8")
    assert focus.current(NOW) is None
    monkeypatch.setenv("FOCUS_CONNECTOR_HOME", str(tmp_path / "none"))
    assert focus.current() is None
