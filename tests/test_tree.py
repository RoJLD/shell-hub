"""The tree of folders, what git sees as changed in it, and the folder a pane and its shell talk through."""

import json
import os
import re
import subprocess
import sys

import pytest

from shell_hub import pane, tree
from shell_hub.cli import main
from shell_hub.errors import StoreError


def git(folder, *words):
    subprocess.run(["git", "-C", str(folder), "-c", "user.name=t", "-c", "user.email=t@example.com",
                    "-c", "core.autocrlf=false", *words], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path):
    top = tmp_path / "work" / "site"
    (top / "src" / "deep").mkdir(parents=True)
    (top / "docs").mkdir()
    for name in ("src/app.py", "src/deep/old.py", "docs/read me.md", "zeta.txt"):
        (top / name).write_text("one\n", encoding="utf-8")
    git(top, "init", "-q")
    git(top, "add", ".")
    git(top, "commit", "-qm", "first")
    return top


@pytest.fixture
def changed(repo):
    (repo / "src" / "app.py").write_text("two\n", encoding="utf-8")
    (repo / "src" / "deep" / "old.py").unlink()
    (repo / "new").mkdir()
    (repo / "new" / "été.txt").write_text("", encoding="utf-8")
    return repo


def looked(folder):
    shown = tree.Tree(str(folder))
    shown.take(tree.read_changes(shown.repos()))
    return shown


def names(shown):
    return [(row.name, row.mark, row.holds) for row in shown.rows]


def go(shown, name):
    shown.selected = next(row.path for row in shown.rows if row.name == name)


def test_the_changes_show_on_the_files_and_on_the_folders_above(changed):
    shown = looked(changed)
    assert names(shown) == [("site", "", True), ("docs", "", False), ("new", "?", False), ("src", "", True),
                            ("zeta.txt", "", False)]
    go(shown, "src")
    shown.key("right")
    go(shown, "new")
    shown.key("right")
    assert ("app.py", "M", False) in names(shown) and ("deep", "", True) in names(shown)
    assert ("été.txt", "?", False) in names(shown)  # git names only the new folder


def test_changed_only_opens_what_holds_a_change_even_a_deleted_file(changed):
    shown = looked(changed)
    shown.key("m")
    assert names(shown) == [("site", "", True), ("new", "?", False), ("src", "", True), ("deep", "", True),
                            ("old.py", "D", False), ("app.py", "M", False)]
    go(shown, "src")
    shown.key("left")  # one of them can still be closed
    assert "app.py" not in [row.name for row in shown.rows]


def test_a_deleted_folder_is_still_there_to_see(repo):
    (repo / "src" / "deep" / "old.py").unlink()
    (repo / "src" / "deep").rmdir()
    shown = looked(repo)
    shown.key("m")
    assert [row.name for row in shown.rows] == ["site", "src", "deep", "old.py"]


def test_marks_of_git():
    out = "UU a\0AA b\0M  c\0 M d\0MM e\0A  f\0R  g\0?? new/dir/\0D  h\0"
    marks = tree.parse_status(out, "top")
    assert list(marks.values()) == ["!", "!", "M", "M", "M", "A", "R", "?", "D"]
    assert os.path.join("top", "new", "dir") in marks


def test_the_repos_opened_below_a_plain_folder_are_asked_too(changed):
    shown = tree.Tree(str(changed.parent))
    assert shown.repos() == []
    go(shown, "site")
    shown.key("right")
    assert shown.repos() == [str(changed)]


def test_the_tree_follows_the_shell(repo, tmp_path):
    shown = tree.Tree(str(repo / "src" / "deep"))
    assert shown.root == str(repo) and shown.current().name == "deep"  # it starts at the top of the repo
    shown.show(str(tmp_path))
    assert shown.root == str(tmp_path)
    shown.show(str(tmp_path / "work"))
    assert shown.root == str(tmp_path) and shown.current().name == "work"


def test_keys_move_open_and_close(repo):
    shown = tree.Tree(str(repo))
    shown.key("down")
    assert shown.current().name == "docs"
    shown.key("right")
    shown.key("right")
    assert shown.current().name == "read me.md"
    shown.key("left")
    assert shown.current().name == "docs"
    shown.key("left")
    assert not shown.current().open
    shown.key("end")
    assert shown.current().name == "zeta.txt"
    shown.key("page-up", 100)
    shown.key("left")  # from the top: one folder higher
    assert shown.root == str(repo.parent) and [row.name for row in shown.rows][:2] == ["work", "site"]
    assert shown.key("enter") == "choose" and shown.key("q") == "close"


def test_left_at_the_root_of_the_disk_stays_there():
    root = os.path.abspath(os.sep)
    shown = tree.Tree(root)
    shown.key("left")
    assert shown.root == root


def test_a_folder_that_goes_away_leaves_the_selection_above(repo):
    shown = tree.Tree(str(repo / "docs"))
    (repo / "docs" / "read me.md").unlink()
    (repo / "docs").rmdir()
    shown.refresh()
    assert shown.current().name == "site"


def plain(line):
    return re.sub(r"\x1b\[[0-9;]*m", "", line)


@pytest.mark.parametrize("size", [(40, 20), (12, 6), (200, 3), (5, 1)])
def test_the_drawing_never_leaves_its_pane(changed, size):
    lines = tree.frame(looked(changed), *size)
    assert len(lines) == size[1]
    assert all(len(plain(line)) < max(size[0], 9) for line in lines)


def test_a_long_name_keeps_its_mark(repo):
    (repo / ("long" * 20 + ".txt")).write_text("", encoding="utf-8")
    line = next(line for line in tree.frame(looked(repo), 30, 20) if "long" in line)
    assert plain(line).endswith("… ?")


def test_the_selection_stays_in_view(tmp_path):
    for number in range(50):
        (tmp_path / f"f{number:02}").touch()
    shown = tree.Tree(str(tmp_path))
    shown.key("end")
    assert any("f49" in line for line in tree.frame(shown, 40, 10))
    shown.key("home")
    assert tmp_path.name[:10] in plain(tree.frame(shown, 40, 10)[0])


def test_a_name_cannot_drive_the_terminal():
    assert tree.cut("a\x1b]0;x\x07b\u202ec", 50) == "a�]0;x�b�c"
    assert tree.cut("日本語", 5) == "日本…"


def row(path, folder=False):
    return tree.Row(str(path), os.path.basename(str(path)), 1, folder)


def test_a_folder_gives_a_cd_and_a_file_its_path(tmp_path):
    here = str(tmp_path)
    assert pane.texts(row(tmp_path / "a b", True), here, "pwsh") == (f"cd '{tmp_path / 'a b'}'", "'a b'")
    assert pane.texts(row(tmp_path / "a.py"), here, "pwsh") == ("a.py", "a.py")
    assert pane.texts(row(tmp_path / "it's.py"), here, "bash")[0] == "'it'\"'\"'s.py'"
    assert pane.texts(row(tmp_path / "$(x).py"), here, "pwsh")[0] == "'$(x).py'"
    assert pane.texts(row(tmp_path / "-rf"), here, "pwsh")[0] == os.path.join(".", "-rf")
    assert pane.texts(row(tmp_path / "s" / "a.py"), here, "bash")[0] == "s/a.py"
    assert str(tmp_path / "a.py") in pane.texts(row(tmp_path / "a.py"), str(tmp_path / "other"), "pwsh")[0]


def test_a_name_that_would_press_enter_is_refused(tmp_path):
    with pytest.raises(StoreError):
        pane.texts(row(str(tmp_path) + "/x\nrm -r y"), str(tmp_path), "bash")


@pytest.mark.parametrize(("window", "free", "left"), [
    ((0, 0, 800, 600), (0, 0, 1920, 1040), 800),  # room on the right
    ((1100, 0, 1920, 600), (0, 0, 1920, 1040), 1100 - pane.WIDTH),  # on the left
    ((-8, -8, 1928, 1048), (0, 0, 1920, 1040), 1920 - pane.WIDTH),  # full screen: over its right side
    ((-1900, 10, -1000, 600), (-1920, 0, 0, 1040), -1000)])  # a second screen
def test_the_window_goes_beside_the_terminal(window, free, left):
    x, top, width, height = pane.spot(window, free)
    assert x == left and free[0] <= x and x + width <= free[2]
    assert free[1] <= top and top + height <= free[3]


def test_keys_of_a_posix_terminal():
    assert pane.decode("\x1b[A\x1bOB\x1b[5~\x1b[1;5C\x1bm\r\x14é") == [
        "up", "down", "page-up", "ignored", "escape", "m", "enter", "ctrl-t", "é"]


@pytest.fixture
def opened(hub_home, monkeypatch):
    """The panes that would have been opened."""
    asked = []
    monkeypatch.setattr(pane, "_place", lambda: {"in": "tmux", "back": "%1"})
    monkeypatch.setattr(pane, "_start", lambda place, command: asked.append(command))
    monkeypatch.delenv("HUB_QUERY", raising=False)
    return asked


def press(*more):
    return main(["tree", "--shell", "bash", "--owner", str(os.getpid()), *more])


def test_the_key_opens_the_pane_then_closes_it(opened, hub_home, capsys):
    link = hub_home / "tree" / str(os.getpid())
    capsys.readouterr()
    assert press() == 0
    given = json.loads((link / "pane.json").read_text(encoding="utf-8"))
    assert given["folder"] == os.getcwd() and opened[0][-2:] == ["--pane", str(link)]
    assert press() == 0 and not link.exists() and len(opened) == 1
    assert capsys.readouterr().out == ""


def test_a_pane_that_died_is_opened_again(opened, hub_home):
    press()
    ended = subprocess.Popen([sys.executable, "-c", ""])
    ended.wait()
    (hub_home / "tree" / str(os.getpid()) / "pid").write_text(str(ended.pid), encoding="utf-8")
    press()
    assert len(opened) == 2


def test_the_key_gives_what_was_chosen(opened, hub_home, monkeypatch, capsys):
    press()
    link = pane.link_of(os.getpid())
    capsys.readouterr()
    for typed, wanted in (("", "cd /a"), ("ls ", "/a")):
        link.write("wanted", "cd /a\n/a\n")
        monkeypatch.setenv("HUB_QUERY", typed)
        assert press() == 0
        assert capsys.readouterr().out == wanted + "\n"
    assert link.folder.is_dir() and link.take() == []


def test_no_place_for_a_pane_is_said_and_leaves_nothing(opened, hub_home, monkeypatch):
    def nowhere():
        raise StoreError("nowhere")

    monkeypatch.setattr(pane, "_place", nowhere)
    assert press() == 2
    assert not (hub_home / "tree" / str(os.getpid())).exists()


def test_what_ended_shells_left_is_swept(opened, hub_home):
    ended = subprocess.Popen([sys.executable, "-c", ""])
    ended.wait()
    old = hub_home / "tree" / str(ended.pid)
    old.mkdir(parents=True)
    press()
    assert not old.exists()


@pytest.mark.parametrize("shell", ["pwsh", "bash", "zsh"])
def test_init_prints_the_script(shell, capsys):
    assert main(["tree", "--init", shell]) == 0
    assert "hub tree" in capsys.readouterr().out


def test_a_semicolon_in_a_path_does_not_start_another_command_of_wt(monkeypatch, hub_home, tmp_path):
    ran = []
    monkeypatch.setenv("HUB_HOME", str(tmp_path / "a;b"))
    monkeypatch.setattr(pane.subprocess, "Popen", lambda command, **_: ran.append(command))
    pane._start({"in": "wt"}, ["hub", "x;y"])
    assert ran[0][-1] == "x\\;y" and not any(re.search(r"(?<!\\);", word) for word in ran[0])
