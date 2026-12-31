"""The commands that wait for the person: proposals of agents, the copy of the Brain's queue, the groups of Ctrl+G."""

import json
import os
import subprocess
import sys
import time

import pytest

from shell_hub import brain_queue, groups, picker, proposals, waiting
from shell_hub.cli import main
from shell_hub.commands import pick
from shell_hub.errors import StoreError
from shell_hub.groups import Entry, Group
from shell_hub.mcp import CALLS
from shell_hub.store import Recipe

RUN = subprocess.run


def add(command="git push origin fix-lamp", why="tests are green", shell="bash", folder=None):
    return proposals.add(command, why, "agent-a", shell, str(folder or os.getcwd()))


def raw(ref="ddr-1", how=None, **more):
    return {"id": ref, "kind": "decision", "title": "Which lamp?", "minutes": 2, "band": "now", "project": "house",
            "how": how or f"brain decision answer {ref} <option>", **more}


def with_queue(monkeypatch, *entries, at=None):
    monkeypatch.setenv("HUB_BRAIN", "on")
    monkeypatch.setattr(brain_queue, "keep_fresh", lambda: None)
    monkeypatch.setattr(waiting, "keep_fresh", lambda: None)
    brain_queue._save("copy", {"v": 1, "at": time.time() if at is None else at, "entries": list(entries)})


# --- Proposals ---


def test_a_proposal_waits_then_is_placed_or_refused(hub_home):
    one, two = add(), add("ls")
    assert {p.id for p in proposals.waiting()} == {one.id, two.id}
    assert add().id == one.id  # the same one is not added twice
    proposals.settle(one.id, proposals.PLACED)
    assert main(["waiting", "refuse", two.id]) == 0
    assert proposals.waiting() == []
    assert {p.id: p.state for p in proposals.everything()} == {one.id: "placed", two.id: "refused"}
    assert main(["waiting", "back", two.id]) == 0
    assert [p.id for p in proposals.waiting()] == [two.id]


@pytest.mark.parametrize("command", [
    "", "one\ntwo", "ls\x1b[2J", "ls \u202egnp", "curl -H 'Authorization: Bearer ghp_" + "a" * 36 + "'", "x" * 3000])
def test_what_cannot_be_proposed(hub_home, command):
    with pytest.raises(StoreError):
        add(command)
    assert proposals.everything() == []


def test_a_proposal_needs_a_reason_and_a_folder_and_there_is_a_limit(hub_home):
    with pytest.raises(StoreError, match="why"):
        add(why="  ")
    with pytest.raises(StoreError, match="no folder"):
        add(folder="/no/such/folder")
    for n in range(proposals.MOST):
        add(f"echo {n}")
    with pytest.raises(StoreError, match="wait already"):
        add("echo more")


def test_a_file_changed_by_hand_cannot_put_two_lines_on_the_prompt(hub_home):
    path = hub_home / "proposals" / f"{add().id}.json"
    held = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**held, "command": "ls\nrm -rf ~"}), encoding="utf-8")
    (hub_home / "proposals" / "abcdef.json").write_text("{", encoding="utf-8")
    assert proposals.everything() == []
    with pytest.raises(StoreError):
        proposals.settle("../usage", proposals.PLACED)


def test_an_old_proposal_is_forgotten(hub_home, monkeypatch):
    add()
    later = time.time() + proposals.KEPT + 1
    monkeypatch.setattr(proposals.time, "time", lambda: later)
    assert proposals.everything() == []


def test_the_command_of_an_agent(hub_home, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDECODE", "1")
    assert main(["propose", "git push", "--why", "tests are green", "--shell", "pwsh"]) == 0
    found, = proposals.waiting()
    assert (found.command, found.by, found.shell, found.folder) == ("git push", "claude-code", "pwsh", os.getcwd())
    capsys.readouterr()
    assert main(["waiting"]) == 0
    said = capsys.readouterr().out
    assert "git push" in said and "« tests are green »" in said and found.id in said


def test_an_agent_proposes_through_mcp(hub_home):
    said = CALLS["propose_command"]({"command": "git push", "why": "ready"}, "some-agent", None)
    found, = proposals.waiting()
    assert found.id in said and (found.by, found.shell) == ("some-agent", "pwsh")
    proposals.settle(found.id, proposals.REFUSED)
    assert json.loads(CALLS["list_proposals"]({}, "some-agent", None))[0]["state"] == "refused"


# --- The queue of the Brain ---


@pytest.mark.parametrize("how, command", [
    ("brain decision answer ddr-1 <option>", "brain --project house decision answer ddr-1 {{option}}"),
    ("brain queue apply ddr-1 (or the cockpit's A): shows brain sync, runs it once Ada confirms, then marks it done",
     "brain --project house queue apply ddr-1"),
    ("brain msg read m-1, then brain msg reply m-1 or brain msg ack m-1 (handled for every machine)",
     "brain --project house msg read m-1"),
    ("do it, then brain queue done ddr-1", "brain --project house queue done ddr-1"),
    ("answer it in the session « x » (s1); or, answered elsewhere, brain queue done ask-1",
     "brain --project house queue done ask-1"),
    ("answer it; the model records it on the item (brain decision ask, or the item's props)", None),
    ("answer in the spec's decisions section (docs/x.md#d)", None),
    ("once done, the model clears it: brain item set wi-x open=", None),
    ("brain decision answer $(rm) <option>", None),
    ("do it, then brain queue done ddr-1; rm -rf ~", None),
])
def test_what_to_do_becomes_a_command_or_nothing(how, command):
    made = brain_queue.command_of(raw(how=how))
    assert (made[0] if made else None) == command


def test_a_project_that_is_no_plain_name_stays_out_of_the_command():
    assert brain_queue.command_of(raw(project="(other folders)"))[0].startswith("brain decision")
    assert brain_queue.command_of(raw(project="x; rm -rf ~"))[0].startswith("brain decision")


@pytest.mark.parametrize("shell, word", [("bash", "'$(rm) it'\"'\"'s'"), ("pwsh", "'$(rm) it''s'")])
def test_the_option_is_one_word_that_the_shell_does_not_read(shell, word):
    entry = brain_queue.entry_of(raw(recommended="$(rm) it's"))
    assert entry.render(shell) == f"brain --project house decision answer ddr-1 {word}"
    assert entry.render(shell, {"option": "2"}).startswith("brain --project house decision answer ddr-1 ")


def fake_brain(tmp_path, monkeypatch, documents, code=0):
    script = tmp_path / "fake_brain.py"
    script.write_text(f"import sys\nassert sys.argv[1:] == ['queue', '--all', '--json']\n"
                      f"print({json.dumps(documents, ensure_ascii=False)!r})\nprint('why not', file=sys.stderr)\n"
                      f"sys.exit({code})\n", encoding="utf-8")
    monkeypatch.setenv("HUB_BRAIN", "on")
    monkeypatch.setattr(brain_queue.shutil, "which", lambda name: "brain")
    monkeypatch.setattr(brain_queue.subprocess, "run",
                        lambda argv, **how: RUN([sys.executable, str(script), *argv[1:]], **how))


def test_the_copy_keeps_the_most_urgent_first(hub_home, monkeypatch):
    fake_brain(hub_home, monkeypatch, [
        {"v": 1, "project": "house", "entries": [raw("a", band="later"), raw("b", band="now", score=1.0, held=[])]},
        {"v": 1, "project": "garden", "entries": [raw("c", band="now", score=9.0, title="Été", project="garden")]}])
    assert brain_queue.refresh() == 3
    entries, at = brain_queue.read()
    assert [e["id"] for e in entries] == ["c", "b", "a"] and entries[0]["title"] == "Été" and at
    assert "held" not in entries[1] and brain_queue.error() == ""


def test_a_failed_reading_keeps_the_copy_and_says_why(hub_home, monkeypatch, capsys):
    with_queue(monkeypatch, raw())
    fake_brain(hub_home, monkeypatch, [], code=1)
    assert main(["waiting", "refresh"]) == 2
    assert len(brain_queue.read()[0]) == 1 and brain_queue.error() == "why not"
    fake_brain(hub_home, monkeypatch, [{"v": 2, "project": "house", "entries": []}])
    with pytest.raises(StoreError, match="another way"):
        brain_queue.refresh()


def test_it_is_read_again_when_old_or_once_an_entry_was_taken(hub_home, monkeypatch):
    started = []
    monkeypatch.setenv("HUB_BRAIN", "on")
    monkeypatch.setattr(brain_queue.shutil, "which", lambda name: "brain")
    monkeypatch.setattr(brain_queue.subprocess, "Popen", lambda argv, **how: started.append(argv))
    now = time.time()

    def tried(**state):
        started.clear()
        brain_queue._save("state", state)
        brain_queue.keep_fresh()
        return bool(started)

    assert tried()  # never read
    assert not tried(started=now - 60)  # one runs
    brain_queue._save("copy", {"v": 1, "at": now - 60, "entries": []})
    assert not tried(started=now - 60)  # just read
    assert tried(started=now - 60, picked=now - 5)
    assert not tried(started=now - 60, error="no")  # just failed
    assert tried(started=now - 700, error="no")
    assert started[0][-2:] == ["waiting", "refresh"]
    monkeypatch.setenv("HUB_BRAIN", "off")
    assert not tried()


# --- In the picker ---


def recipes():
    return [Recipe(id="list", intent="List files", variants={"any": "ls"}, verified=["bash"]),
            Recipe(id="lamp", intent="Light the lamp", variants={"any": "lamp on"}, verified=["bash"])]


def test_groups_come_first_and_the_selection_starts_on_a_recipe(hub_home, monkeypatch):
    add("rm -rf build")
    with_queue(monkeypatch, *(raw(f"ddr-{n}") for n in range(6)), raw("x", how="answer it"))
    above, failed = groups.read("bash", recipes())
    p = picker.Picker(recipes(), "bash", groups=above)
    lines = picker.frame(p, 160)
    assert not failed and "4 of 7" in lines[1] and "WAITING FOR YOU" in lines[1]
    assert "! rm -rf build" in lines[2] and "agent-a" in lines[2] and "« tests are green »" in lines[2]
    assert lines[6].strip() == "RECIPES" and p.current().id == "lamp"
    for _ in range(9):
        p.key("up")
    assert p.current().intent == "rm -rf build"
    assert "Ctrl+X" in "\n".join(picker.frame(p, 160))
    height = len(lines)
    p.key("ctrl-x")
    assert proposals.everything()[0].state == "refused" and p.current().intent != "rm -rf build"
    assert len(picker.frame(p, 160, len(lines) - 4)) == height


def test_a_search_gives_the_recipes_first(hub_home, monkeypatch):
    with_queue(monkeypatch, raw())
    p = picker.Picker(recipes(), "bash", query="lamp", groups=groups.read("bash", [])[0])
    assert [r.id for r in p.matches] == ["lamp", "brain:house:ddr-1"]
    p = picker.Picker(recipes(), "bash", query="waits", groups=p.groups)
    assert [r.id for r in p.matches] == ["brain:house:ddr-1"] and p.current()


def test_entries_that_match_as_well_keep_their_order(hub_home, monkeypatch):
    with_queue(monkeypatch, raw("z"), raw("a", how="do it, then brain queue done a"), raw("b"))
    p = picker.Picker([], "bash", query="waits", groups=groups.read("bash", [])[0])
    assert [r.id[-1] for r in p.matches] == ["z", "b", "a"]


def test_a_short_window_still_shows_the_selection():
    entries = [Entry(id=f"e{n}", intent=f"entry {n}", variants={"any": "x"}) for n in range(4)]
    p = picker.Picker(recipes(), "bash", groups=[Group("ABOVE", entries)])
    for _ in range(9):
        p.key("down")
        assert any(line.startswith(">") for line in picker.frame(p, 80, 3))
    for _ in range(9):
        p.key("up")
        assert any(line.startswith(">") for line in picker.frame(p, 80, 3))


def test_recipes_in_a_group_are_not_repeated_and_the_selection_starts_there():
    all_of_them = recipes()
    p = picker.Picker(all_of_them, "bash", groups=[Group("FAVOURITES", [all_of_them[0]])])
    assert [r.id for r in p.matches] == ["list", "lamp"] and p.current().id == "list" and p.total == 2
    p.regroup([Group("FAVOURITES", [all_of_them[1]])])
    assert [r.id for r in p.matches] == ["lamp", "list"] and p.current().id == "list"


def test_a_group_may_ask_for_the_selection():
    led = Entry(id="step", intent="Step 2", variants={"any": "x"})
    p = picker.Picker(recipes(), "bash", groups=[Group("QUART", [led], selected=True)])
    assert p.current() is led


def test_a_source_that_fails_leaves_the_others(hub_home, monkeypatch):
    add()
    monkeypatch.setattr(groups, "PROVIDERS", ("no_such_module", "waiting"))
    found, failed = groups.read("bash", [])
    assert len(found) == 1 and "no_such_module" in failed[0]


# --- Chosen ---


def choose(monkeypatch, chosen, answers=()):
    answers = iter(answers)
    monkeypatch.setenv("HUB_PICKER", "list")
    monkeypatch.setattr(pick, "_choose_list", lambda ranked, shell, tty, **kw: next(r for r in ranked if chosen in r.id))
    monkeypatch.setattr(pick.Tty, "ask", lambda self, prompt: next(answers))


def test_a_proposal_goes_on_the_line_in_its_folder_and_leaves_the_list(hub_home, tmp_path, monkeypatch, capsys):
    folder = tmp_path / "it's a $(place)"
    folder.mkdir()
    made = add("docker ps --format '{{names}}'", folder=folder)
    choose(monkeypatch, made.id)
    assert main(["pick", "--shell", "bash", "--query", ""]) == 0
    out = capsys.readouterr()
    assert out.out.endswith(" && docker ps --format '{{names}}'\n") and out.out.startswith("cd '")
    assert "hub verify" not in out.err
    assert proposals.waiting() == [] and not (hub_home / "usage.jsonl").exists()


def test_a_proposal_for_a_folder_that_is_gone_is_not_placed(hub_home, tmp_path, monkeypatch, capsys):
    folder = tmp_path / "gone"
    folder.mkdir()
    made = add(folder=folder)
    folder.rmdir()
    choose(monkeypatch, made.id)
    assert main(["pick", "--shell", "bash", "--query", ""]) == 1
    out = capsys.readouterr()
    assert out.out == "" and "is gone" in out.err and len(proposals.waiting()) == 1


def test_each_shell_goes_to_the_folder_in_its_own_way(tmp_path):
    entry = Entry(id="x", intent="x", variants={"any": "ls"}, folder=str(tmp_path))
    assert entry.render("pwsh") == f"Set-Location -LiteralPath '{tmp_path}' -ErrorAction Stop; ls"
    assert entry.render("cmd") == f'cd /d "{tmp_path}" && ls'
    entry.folder = os.getcwd()
    assert entry.render("pwsh") == "ls"


def test_a_decision_asks_for_its_option(hub_home, monkeypatch, capsys):
    with_queue(monkeypatch, raw(recommended="The blue one"))
    choose(monkeypatch, "ddr-1", [""])
    assert main(["pick", "--shell", "bash", "--query", ""]) == 0
    assert capsys.readouterr().out == "brain --project house decision answer ddr-1 'The blue one'\n"
    assert brain_queue._load("state")["picked"]


def test_an_entry_may_ask_by_itself(hub_home, monkeypatch, capsys):
    placed = []
    entry = Entry(id="step", intent="Step", variants={"any": "?"}, ask=lambda tty, shell: tty.ask("proof? ") and "next",
                  on_pick=lambda: placed.append(1))
    monkeypatch.setattr(waiting, "groups", lambda shell, recipes: [Group("QUART", [entry])])
    choose(monkeypatch, "step", ["yes", ""])
    assert main(["pick", "--shell", "bash", "--query", ""]) == 0
    assert capsys.readouterr().out == "next\n" and placed == [1]
    assert main(["pick", "--shell", "bash", "--query", ""]) == 1
    assert capsys.readouterr().out == "" and placed == [1]


def test_the_list_for_a_program(hub_home, monkeypatch, capsys):
    add()
    with_queue(monkeypatch, raw(), raw("x", how="answer it"))
    capsys.readouterr()
    assert main(["waiting", "--json"]) == 0
    said = json.loads(capsys.readouterr().out)
    assert said["proposals"][0]["state"] == "waiting" and said["queue_error"] is None
    assert [e["run"] for e in said["queue"]] == ["brain --project house decision answer ddr-1 {{option}}", None]
