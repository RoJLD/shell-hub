"""The item of the Brain a session is for, read from stores made here: every name in them is made up."""

import json

import pytest

from shell_hub import linked
from shell_hub.cli import main
from shell_hub.commands import sessions
from shell_hub.errors import StoreError
from shell_hub.sessions import places

WORK = """\
- {id: wi-paint-door, type: WorkItem, status: doing, title: "Paint the door", props: {open: "Which day?"}}
- {id: wi-paint-door-frame, type: WorkItem, status: todo, title: "Paint its frame"}
- {id: wi-old-roof, type: WorkItem, status: done, title: "Mend the roof", props: {open: "Which tiles?"}}
"""


def record(root, name, status="pending", items=("wi-paint-door",), **more):
    folder = root / "records" / "ddr"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.yaml").write_text(json.dumps(
        {"v": 1, "id": name, "title": f"Title of {name}", "question": "?", "status": status,
         "links": {"items": list(items)}, **more}), encoding="utf-8")


def repo(top, branch="main", work=None):
    (top / ".git").mkdir(parents=True)
    (top / ".git" / "HEAD").write_text(f"ref: refs/heads/{branch}\n", encoding="utf-8")
    if work:
        nodes = top / "notes" / "graph" / "nodes"
        nodes.mkdir(parents=True)
        (nodes / "work.yaml").write_text(work, encoding="utf-8")
    return top


@pytest.fixture(autouse=True)
def brains(tmp_path, monkeypatch):
    """A personal brain that knows a house, whose store is in its own repo, and a shop, in a folder of the brain."""
    monkeypatch.delenv("HUB_BRAIN", raising=False)
    mine = repo(tmp_path / "mine", work="- {id: wi-rest, type: WorkItem, status: todo, title: Rest}\n")
    monkeypatch.setenv("BRAIN_PERSONAL", str(mine))
    (mine / "projects.yaml").write_text(
        "me: {root: .}\nhouse: {root: ../house-code}\nshop: {root: ., stores: [projects/shop/graph]}\n"
        "gone: {root: ../gone}\nother: {title: x, access: read}\nodd: 3\n", encoding="utf-8")
    shop = mine / "projects" / "shop" / "graph" / "nodes"
    shop.mkdir(parents=True)
    (shop / "work.yaml").write_text("- {id: wi-sell, type: WorkItem, status: todo, title: Sell}\n", encoding="utf-8")
    repo(tmp_path / "house-code", work=WORK)
    return tmp_path


def test_the_item_and_what_waits_on_it(brains):
    record(brains / "house-code", "ddr-colour", recommendation={"option": "blue", "why": "it lasts"})
    record(brains / "house-code", "ddr-answered", status="answered", question="is it pending?")
    record(brains / "house-code", "ddr-frame", items=["wi-paint-door-frame"])
    record(brains / "mine", "ddr-buy", kind="action")  # the decisions of a repo can be in the personal brain
    found = linked.find("wi-paint-door", str(brains))
    assert (found.ref, found.title, found.status) == ("brain:house:wi-paint-door", "Paint the door", "doing")
    assert [(w.id, w.kind, w.recommended, w.how) for w in found.pending] == [
        ("ddr-colour", "decision", "blue", "brain decision answer ddr-colour <option>"),
        ("ddr-buy", "action", "", "brain queue done ddr-buy"),
        ("wi-paint-door:open", "decision", "", "")]


def test_an_item_of_each_project_is_found_by_its_reference(brains):
    assert linked.find("brain:shop:wi-sell", "").ref == "brain:shop:wi-sell"
    assert linked.find("wi-rest", "").project == "me"
    with pytest.raises(StoreError, match="no item wi-sell"):
        linked.find("brain:house:wi-sell", "")


@pytest.mark.parametrize("said", ["", "door", "house:wi-paint-door", "wi-a b", "wi-../x", "brain::wi-x"])
def test_what_is_no_item_is_refused(said):
    with pytest.raises(StoreError, match="not an item"):
        linked.find(said, "")


def test_a_closed_item_asks_for_nothing(brains):
    assert linked.find("wi-old-roof", "").pending == []


def test_the_branch_names_it_until_the_person_chooses(brains):
    house = brains / "house-code"
    assert linked.of("", str(house)) is None
    (house / ".git" / "HEAD").write_text("ref: refs/heads/claude/paint-door-frame\n", encoding="utf-8")
    (house / "deep").mkdir()
    found = linked.of("", str(house / "deep"))
    assert (found.ref, found.chosen_by) == ("brain:house:wi-paint-door-frame", "branch")
    found = linked.of("brain:shop:wi-sell", str(house))
    assert (found.title, found.chosen_by) == ("Sell", "chosen")


def test_an_item_that_is_gone_keeps_its_name(brains, monkeypatch):
    found = linked.of("brain:shop:wi-lost", "")
    assert (found.ref, found.project, found.id, found.title) == ("brain:shop:wi-lost", "shop", "wi-lost", "")
    monkeypatch.setenv("HUB_BRAIN", "off")
    assert linked.of("brain:shop:wi-sell", "").title == ""
    assert linked.of("", str(brains / "house-code")) is None


def test_what_a_file_holds_does_not_move_the_terminal(brains):
    record(brains / "house-code", "ddr-trap", title="a\x1b[2Jb")
    assert "\x1b" not in linked.find("wi-paint-door", "").pending[0].title


def test_without_a_brain_nothing_breaks(tmp_path, monkeypatch):
    monkeypatch.setenv("BRAIN_PERSONAL", str(tmp_path / "nowhere"))
    assert linked.of("", str(repo(tmp_path / "code", "wi-paint-door"))) is None
    with pytest.raises(StoreError, match="no item"):
        linked.find("wi-paint-door", "")


@pytest.fixture
def stopped(brains, monkeypatch):
    """A session that a restart stopped, in the house."""
    folder = brains / "sessions"
    folder.mkdir()
    monkeypatch.setenv("HUB_SESSIONS", str(folder))
    monkeypatch.setattr(sessions, "_on_windows", lambda: None)
    monkeypatch.setattr(sessions, "_my_session", lambda: None)

    def link(name, state, lot):
        state.lot = lot
        places.write_state(name, state)

    monkeypatch.setattr(sessions, "_link", link)
    places.write_state("work", places.State(
        id="1", shell="pwsh", command=["pwsh"], folder=str(brains / "house-code"), venv="", started=1.5, address="",
        key="00", holder=3))
    return folder


def test_the_command_chooses_shows_and_forgets(stopped, brains, capsys):
    record(brains / "house-code", "ddr-colour", recommendation={"option": "blue"})
    assert main(["sessions", "lot", "work"]) == 1
    assert "--set ITEM" in capsys.readouterr().out
    assert main(["sessions", "lot", "work", "--set", "wi-paint-door"]) == 0
    out = capsys.readouterr().out
    assert "brain:house:wi-paint-door" in out and "recommended: blue" in out
    assert places.read_state("work").lot == "brain:house:wi-paint-door"
    assert main(["sessions"]) == 0
    assert "wi-paint-door (2 waiting for you)" in capsys.readouterr().out
    assert main(["sessions", "lot", "work", "--set", "wi-nothing"]) == 2
    assert places.read_state("work").lot == "brain:house:wi-paint-door"
    assert main(["sessions", "lot", "work", "--clear"]) == 0
    assert places.read_state("work").lot == ""


def test_the_command_says_which_session_it_wants(stopped, capsys):
    assert main(["sessions", "lot"]) == 2
    assert main(["sessions", "lot", "nope"]) == 2
    assert "nope" in capsys.readouterr().err


def test_a_session_of_an_older_hub_is_still_read(stopped):
    file = stopped / "work.json"
    held = json.loads(file.read_text(encoding="utf-8"))
    del held["lot"]
    file.write_text(json.dumps(held), encoding="utf-8")
    assert places.read_state("work").lot == ""
    del held["key"]
    file.write_text(json.dumps(held), encoding="utf-8")
    with pytest.raises(StoreError, match="damaged"):
        places.read_state("work")


def test_another_program_gets_the_item(stopped, monkeypatch):
    monkeypatch.setattr(sessions.sys, "platform", "win32")
    monkeypatch.setattr(sessions, "_status", lambda state: ("stopped", ""))
    assert sessions._as_json()[0]["lot"] is None
    state = places.read_state("work")
    state.lot = "brain:house:wi-paint-door"
    places.write_state("work", state)
    lot = json.loads(json.dumps(sessions._as_json()))[0]["lot"]
    assert lot["ref"] == state.lot and lot["pending"][0]["id"] == "wi-paint-door:open"
