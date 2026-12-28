"""The lot in progress, read from stores made here: every name in them is made up."""

import json
import os
import subprocess
import sys

import pytest

from shell_hub import brain, picker
from shell_hub.cli import main

WORK = """\
# the work of a made-up project
- {id: wi-paint-door, type: WorkItem, status: doing, title: "Paint the door", props: {lot: "B"}}
- {id: wi-fix-lamp, type: WorkItem, status: todo,
   title: "Fix the lamp",
   props: {created: "2026-01-02"}}
- {id: wi-sweep, type: WorkItem, status: doing, title: "Sweep"}
- {id: wi-old-roof, type: WorkItem, status: done, title: "Mend the roof"}
"""


def _wave(n, status, **props):
    return f"- {{id: wave-s{n}, type: Milestone, status: {status}, title: \"Wave s{n}\", props: {{kind: wave, seq: {n}}}}}\n"


def _store(top, files):
    nodes = top / "notes" / "graph" / "nodes"
    nodes.mkdir(parents=True)
    for name, text in files.items():
        (nodes / name).write_text(text, encoding="utf-8")
    return top


def _repo(top, branch="main"):
    (top / ".git").mkdir(parents=True)
    (top / ".git" / "HEAD").write_text(f"ref: refs/heads/{branch}\n", encoding="utf-8")
    return top


@pytest.fixture(autouse=True)
def alone(tmp_path, monkeypatch):
    monkeypatch.delenv("HUB_BRAIN")
    monkeypatch.delenv("BRAIN_PERSONAL", raising=False)
    monkeypatch.setenv("BRAIN_HOME", str(tmp_path / "brain-home"))


@pytest.fixture
def house(tmp_path, monkeypatch):
    top = _store(_repo(tmp_path / "house"), {"work.yaml": WORK, "waves.yaml": _wave(10, "pending") + _wave(9, "pending")
                                             + _wave(8, "reached")})
    monkeypatch.chdir(top)
    return top


def test_what_is_in_progress_then_the_first_wave_not_closed(house):
    assert brain.line(brain.current()) == "house: lot B, Paint the door (+1 in progress) · Wave s9"


@pytest.mark.parametrize("branch", ["wi-fix-lamp", "claude/fix-lamp", "fix-lamp-3fa9c1"])
def test_the_item_the_branch_names_comes_first(house, branch):
    (house / ".git" / "HEAD").write_text(f"ref: refs/heads/{branch}\n", encoding="utf-8")
    assert brain.line(brain.current()) == "house: Fix the lamp · Wave s9"


@pytest.mark.parametrize("branch", ["old-roof", "lamp", "something-else"])
def test_a_closed_item_or_a_vague_name_is_not_the_lot(house, branch):
    (house / ".git" / "HEAD").write_text(f"ref: refs/heads/{branch}\n", encoding="utf-8")
    assert brain.current().branch is None


def test_a_name_two_items_end_with_is_left_alone():
    assert brain._named_by("blue-door", ["wi-a-blue-door", "wi-b-blue-door"]) is None
    assert brain._named_by("blue-door", ["wi-a-blue-door", "ms-blue-door"]) == "wi-a-blue-door"


def test_the_branch_of_a_worktree(house, tmp_path, monkeypatch):
    git = _repo(tmp_path / "main") / ".git" / "worktrees" / "lamp"
    git.mkdir(parents=True)
    (git / "HEAD").write_text("ref: refs/heads/wi-fix-lamp\n", encoding="utf-8")
    top = _store(tmp_path / "lamp", {"work.yaml": WORK})
    (top / ".git").write_text(f"gitdir: {git}\n", encoding="utf-8")
    monkeypatch.chdir(top)
    lot = brain.current()
    assert (lot.project, lot.branch.id) == ("main", "wi-fix-lamp")


def test_a_large_store_is_not_read_whole(tmp_path, monkeypatch):
    files = {f"wi-item-{n}.yaml": f"- {{id: wi-item-{n}, type: WorkItem, status: doing, title: \"Item {n}\"}}\n"
             for n in range(brain.SMALL + 5)}
    top = _store(_repo(tmp_path / "town", "item-7"), {**files, "wave-s3.yaml": _wave(3, "pending")})
    monkeypatch.chdir(top)
    read = []
    real = brain._nodes
    monkeypatch.setattr(brain, "_nodes", lambda path, *words: read.append(path.name) or real(path, *words))
    assert brain.line(brain.current()) == "town: Item 7 · Wave s3"
    assert read == ["wave-s3.yaml", "wi-item-7.yaml"]


def test_elsewhere_the_personal_brain_answers(house, tmp_path, monkeypatch):
    home = tmp_path / "brain-home"
    home.mkdir()
    (home / "personal.json").write_text(json.dumps({"root": str(house)}), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert brain.current().project == "house"
    monkeypatch.chdir(_repo(tmp_path / "code", "fix-lamp"))  # a code repo whose backlog is in the Brain
    assert brain.current().branch.id == "wi-fix-lamp"


def test_nothing_to_show_is_no_error(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert brain.current() is None and brain.line(None) == ""
    assert main(["lot"]) == 1
    assert "no lot in progress" in capsys.readouterr().out
    monkeypatch.chdir(_store(_repo(tmp_path / "broken"), {"work.yaml": "- {id: wi-x, status: doing, WorkItem\n- [\n",
                                                          "bytes.yaml": ""}))
    (tmp_path / "broken" / "notes" / "graph" / "nodes" / "bytes.yaml").write_bytes(b"- \xff\xfe WorkItem\n")
    assert brain.current() is None


def test_a_long_title_leaves_room_for_the_wave():
    lot = brain.Lot("house", branch=brain.Item("wi-a", "word " * 80), wave=brain.Item("wave-s1", "Wave s1"))
    assert brain.line(lot).endswith("… · Wave s1") and len(brain.line(lot)) < 90


def test_off(house, monkeypatch):
    monkeypatch.setenv("HUB_BRAIN", "off")
    assert brain.current() is None


def test_a_title_cannot_move_the_cursor(tmp_path, monkeypatch):
    title = r'"Red \e[31m\nsecond line"'
    monkeypatch.chdir(_store(_repo(tmp_path / "x"), {
        "work.yaml": f"- {{id: wi-a, type: WorkItem, status: doing, title: {title}}}\n"}))
    assert brain.line(brain.current()).isprintable()


def test_reading_changes_nothing(house, capsys):
    def state():
        return {p: (p.stat().st_mtime_ns, p.read_bytes()) for p in house.rglob("*") if p.is_file()}

    before = state()
    assert main(["lot"]) == 0
    assert "Sweep  [wi-sweep]" in capsys.readouterr().out
    assert state() == before


def test_the_list_shows_it_and_stdout_holds_the_command_alone(house, hub_home):
    done = subprocess.run([sys.executable, "-m", "shell_hub.cli", "pick", "--shell", "bash", "--query=port"],
                          input="1\n3000\n", env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                          capture_output=True, encoding="utf-8")
    assert "house: lot B" in done.stderr and "house" not in done.stdout


def test_the_built_in_picker_and_fzf_show_it(house, hub_home, monkeypatch):
    from shell_hub.commands import pick
    from shell_hub.store import load

    seen = {}
    monkeypatch.setattr(picker, "run", lambda state: seen.update(line=state.context))
    monkeypatch.setattr(pick, "_ways", lambda: ["builtin"])
    main(["pick", "--shell", "bash", "--query="])
    assert seen["line"].startswith("house: lot B")

    class Done:
        returncode, stdout = 1, "\n"

    monkeypatch.setattr(pick.subprocess, "run", lambda argv, **kw: seen.update(argv=argv) or Done())
    pick._choose_fzf(load()[:2], "bash", "", "house: x")
    assert seen["argv"][-2:] == ["--header", "house: x"]
    pick._choose_fzf(load()[:2], "bash", "")
    assert "--header" not in seen["argv"]


def test_the_frame_has_one_more_line_only_when_there_is_a_lot(hub_home):
    from shell_hub.store import load

    bare = picker.Picker(load(), "bash")
    full = picker.Picker(load(), "bash", context="house: " + "x" * 200)
    lines = picker.frame(full, width=60)
    assert lines[:1] + lines[2:] == picker.frame(bare, width=60)
    assert lines[1].startswith("  house:") and len(lines[1]) < 60
    full.key("z")
    full.key("#")
    assert len(picker.frame(full, width=60)) == len(lines)


@pytest.mark.skipif(sys.platform == "win32", reason="needs a POSIX pseudo-terminal")
@pytest.mark.parametrize("key", ["\r", "\x1b"])
def test_nothing_of_it_stays_on_the_screen(key, house, hub_home):
    pytest.importorskip("pyte")
    from test_binding_pty import Terminal

    env = {**os.environ, "HUB_PICKER": "builtin", "TERM": "xterm"}
    env.pop("HUB_NO_TTY")
    (hub_home / "recipes" / "local.yaml").write_text(
        "- id: say-mark\n  intent: zzmarker words\n  variants:\n    any: echo done-42\n", encoding="utf-8")
    term = Terminal([sys.executable, "-m", "shell_hub.cli", "pick", "--shell", "bash", "--query=zzmarker"], env)
    try:
        assert term.wait_for("house: lot B"), term.seen
        assert any("house: lot B" in row for row in term.rows())
        term.send(key)
        term.read(3)
        rows = "\n".join(term.rows())
        assert "house" not in rows and "hub>" not in rows and "[say-mark]" not in rows
        assert ("done-42" in rows) == (key == "\r")
    finally:
        term.close()
