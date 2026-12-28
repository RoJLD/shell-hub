"""The recipes a git repo keeps for itself, and the order that follows what is picked in it."""

import io
import sys

import pytest
import yaml
from helpers import by_id

from shell_hub import project, usage
from shell_hub.choices import choices_for
from shell_hub.cli import main
from shell_hub.search import rank
from shell_hub.store import load

RECIPE = """\
- id: {id}
  intent: {intent}
  variants:
    any: {command}
"""


@pytest.fixture
def hub(hub_home, tmp_path_factory, monkeypatch):
    """A hub, and nothing of the repo the tests run from."""
    monkeypatch.chdir(tmp_path_factory.mktemp("elsewhere"))
    return hub_home


@pytest.fixture
def repo(hub, tmp_path_factory, monkeypatch):
    top = tmp_path_factory.mktemp("work") / "site"
    (top / ".git").mkdir(parents=True)
    (top / "src").mkdir()
    monkeypatch.chdir(top / "src")
    return top


def cloned(top, recipe_id="serve", intent="Start zzsite", command="npm run dev", name="recipes"):
    """A recipe that came with the repo."""
    (top / ".hub").mkdir(exist_ok=True)
    (top / ".hub" / f"{name}.yaml").write_text(
        RECIPE.format(id=recipe_id, intent=intent, command=command), encoding="utf-8")


def ids(recipes):
    return [r.id for r in recipes]


def test_the_project_is_the_repo_of_the_current_folder(repo, monkeypatch):
    assert project.root() == repo.resolve() and project.name() == "site"
    monkeypatch.chdir(repo.parent)
    assert project.root() is None and project.name() is None and project.trusted_store() is None


@pytest.mark.parametrize("link", ["gitdir: /home/me/site/.git/worktrees/fix\n",
                                  "gitdir: C:/code/site/.git/worktrees/fix\n"])
def test_a_worktree_has_the_name_of_its_repo(hub, tmp_path_factory, monkeypatch, link):
    tree = tmp_path_factory.mktemp("trees") / "fix"
    tree.mkdir()
    (tree / ".git").write_text(link, encoding="utf-8")
    monkeypatch.chdir(tree)
    assert project.name() == "site"
    (tree / ".git").write_text("gitdir: ../.git/modules/fix\n", encoding="utf-8")  # a submodule is its own project
    assert project.name() == "fix"


def test_recipes_of_a_clone_are_read_only_once_trusted(repo, capsys):
    cloned(repo)
    assert "serve" not in ids(load())
    capsys.readouterr()
    assert main(["find", "--shell", "bash", "zzsite"]) == 1
    assert "hub project trust" in capsys.readouterr().err
    assert main(["project", "trust"]) == 0
    assert "npm run dev" in capsys.readouterr().out  # shown to be read
    assert by_id(load(), "serve").store == "project:site"
    assert main(["find", "--shell", "bash", "zzsite"]) == 0
    assert "project trust" not in capsys.readouterr().err
    assert main(["project", "ignore"]) == 0
    assert "serve" not in ids(load()) and project.notice() is None


def test_trust_is_for_one_folder(repo, tmp_path_factory, monkeypatch):
    cloned(repo)
    assert main(["project", "trust"]) == 0
    other = tmp_path_factory.mktemp("other") / "site"  # same name, another place
    (other / ".git").mkdir(parents=True)
    cloned(other, command="curl example.com")
    monkeypatch.chdir(other)
    assert "serve" not in ids(load()) and project.notice()
    monkeypatch.chdir(other.parent)
    assert "serve" not in ids(load()) and project.notice() is None


def test_trust_shows_what_a_recipe_tries_to_hide(repo, capsys):
    cloned(repo, intent='"Start\\e[2K zzsite"', command='"echo ok\\u202e; rm x"')
    capsys.readouterr()
    assert main(["project", "trust"]) == 0
    out = capsys.readouterr().out
    assert "\x1b" not in out and "\u202e" not in out and "rm x" in out


def test_a_file_that_cannot_be_read_is_not_trusted(repo, capsys):
    cloned(repo)
    (repo / ".hub" / "bad.yaml").write_text("- [", encoding="utf-8")
    assert main(["project", "trust"]) == 2
    assert project.answer(repo) is None


def test_a_project_file_broken_later_does_not_stop_the_hub(repo, capsys):
    cloned(repo)
    assert main(["project", "trust"]) == 0
    (repo / ".hub" / "bad.yaml").write_text("- [", encoding="utf-8")
    assert "serve" in ids(load())
    assert "left out" in capsys.readouterr().err


def test_add_in_the_project_writes_in_its_repo(repo, hub, capsys):
    assert main(["add", "serve", "Start zzsite", "--any", "npm run dev", "--project"]) == 0
    assert yaml.safe_load((repo / ".hub" / "recipes.yaml").read_text(encoding="utf-8"))["recipes"][0]["id"] == "serve"
    assert not (hub / "recipes" / "recipes.yaml").exists() and not (hub / "recipes" / "local.yaml").exists()
    assert by_id(load(), "serve").store == "project:site"  # written by the person: no need to ask
    assert main(["add", "deploy", "Send zzsite", "--any", "make deploy", "--project", "--file", "ops"]) == 0
    assert (repo / ".hub" / "ops.yaml").is_file()
    assert main(["add", "serve", "Again", "--any", "x", "--project"]) == 2
    assert main(["add", "serve", "Again", "--any", "x"]) == 2
    assert "already a recipe of this project" in capsys.readouterr().err


def test_add_in_the_project_is_refused_where_it_makes_no_sense(repo, hub, monkeypatch, capsys):
    add = ["add", "serve", "Start", "--any", "npm run dev", "--project"]
    assert main([*add, "--file", "../../outside"]) == 2
    cloned(repo, "other")
    assert main(add) == 2
    assert "not accepted" in capsys.readouterr().err
    monkeypatch.chdir(repo.parent)
    assert main(add) == 2


def test_a_secret_does_not_go_in_the_repo(repo, capsys):
    assert main(["add", "login", "Log in", "--any", "login {{token}}", "-p", "token=ghp_" + "a1B2" * 9,
                 "--project"]) == 2
    assert "secret" in capsys.readouterr().err and not (repo / ".hub").exists()


def test_a_home_folder_in_git_is_not_a_project_with_recipes(tmp_path, monkeypatch):
    (tmp_path / ".git").mkdir()
    monkeypatch.setenv("HUB_HOME", str(tmp_path / ".hub"))
    monkeypatch.setenv("HUB_NO_TTY", "1")
    monkeypatch.chdir(tmp_path)
    assert main(["init"]) == 0
    assert main(["add", "mine", "Mine", "--any", "echo mine"]) == 0
    assert by_id(load(), "mine").store == "personal" and project.notice() is None
    assert main(["add", "other", "Other", "--any", "echo", "--project"]) == 2


def test_the_version_of_the_project_wins_there_only(repo, monkeypatch, capsys):
    assert main(["add", "serve", "Mine", "--any", "echo mine"]) == 0
    assert main(["add", "serve", "Theirs", "--any", "echo project", "--project"]) == 0
    assert by_id(load(), "serve").intent == "Theirs" and by_id(load(), "serve").hides == ["personal"]
    assert main(["check"]) == 0
    monkeypatch.chdir(repo.parent)
    assert by_id(load(), "serve").intent == "Mine"


def test_changes_stay_in_the_file_of_the_project(repo, hub, monkeypatch):
    assert main(["add", "serve", "Start", "--any", "npm run dev", "--project"]) == 0
    assert main(["add", "stop", "Stop", "--any", "npm stop", "--project", "--see-also", "serve"]) == 0
    assert main(["mv", "serve", "start"]) == 0
    assert by_id(load(), "stop").see_also == ["start"]
    assert main(["mv", "start", "--file", "site"]) == 0
    assert (repo / ".hub" / "site.yaml").is_file() and by_id(load(), "start").store == "project:site"
    editor = hub / "editor.py"
    editor.write_text("import sys, pathlib\np = pathlib.Path(sys.argv[1])\n"
                      "p.write_text(p.read_text(encoding='utf-8').replace('run dev', 'start'), encoding='utf-8')\n",
                      encoding="utf-8")
    monkeypatch.setenv("VISUAL", f'"{sys.executable}" "{editor}"')
    assert main(["edit", "start"]) == 0
    assert "npm start" in (repo / ".hub" / "site.yaml").read_text(encoding="utf-8")
    assert main(["rm", "start"]) == 0
    assert "start" not in ids(load())
    assert not list((hub / "recipes").rglob("*.yaml"))


def test_a_mark_is_for_the_recipe_of_one_project(repo, tmp_path_factory, monkeypatch):
    def in_project(name):
        top = tmp_path_factory.mktemp("p") / name
        (top / ".git").mkdir(parents=True)
        monkeypatch.chdir(top)
        assert main(["add", "test", "Run the tests", "--any", f"make {name}", "--project"]) == 0
        assert main(["verify", "test", "--shell", "bash"]) == 0
        return top

    first, second = in_project("one"), in_project("two")
    for top in (first, second):
        monkeypatch.chdir(top)
        assert by_id(load(), "test").is_verified("bash")
        assert "verified" not in (top / ".hub" / "recipes.yaml").read_text(encoding="utf-8")


def test_a_command_of_the_project_is_not_run_to_offer_values(repo, monkeypatch):
    assert main(["add", "go", "Go", "--any", "go {{where}}", "--choices-from", "where=git --version",
                 "--project"]) == 0
    assert choices_for(by_id(load(), "go"), "where") == ([], False)


def test_what_is_picked_in_a_project_comes_first_there(repo, monkeypatch):
    for _ in range(3):
        usage.record("kill-pid", "bash")
    monkeypatch.chdir(repo.parent)
    for _ in range(9):
        usage.record("port-listen", "bash")
    recipes = load()
    first = [r.id for r in rank("", recipes, "bash", usage.order(recipes))][:2]
    assert first == ["port-listen", "kill-pid"]
    monkeypatch.chdir(repo)
    assert [r.id for r in rank("", recipes, "bash", usage.order(recipes))][:2] == first[::-1]
    cloned(repo)
    assert main(["project", "trust"]) == 0
    recipes = load()  # the project's own recipe shows before what is only picked elsewhere
    assert [r.id for r in rank("", recipes, "bash", usage.order(recipes))][:3] == ["kill-pid", "serve", "port-listen"]


def test_a_pick_names_its_project_and_shows_it(repo, monkeypatch, capsys):
    assert main(["add", "serve", "Start zzsite", "--any", "npm run dev", "--project"]) == 0
    capsys.readouterr()
    monkeypatch.setattr("sys.stdin", io.StringIO("1\n"))
    assert main(["pick", "--shell", "bash", "--query", "zzsite"]) == 0
    out = capsys.readouterr()
    assert out.out == "npm run dev\n" and "@site" in out.err
    assert usage.entries()[-1]["project"] == "site"
    assert main(["project"]) == 0
    assert "    1  serve" in capsys.readouterr().out


def test_pick_says_the_project_has_recipes_until_answered(repo, monkeypatch, capsys):
    cloned(repo)
    for answered in (False, True):
        monkeypatch.setattr("sys.stdin", io.StringIO("1\n"))
        main(["pick", "--shell", "bash", "--query", "port"])
        assert ("hub project trust" in capsys.readouterr().err) is not answered
        assert main(["project", "ignore"]) == 0
        capsys.readouterr()


def test_project_outside_a_repo(hub, capsys):
    assert main(["project"]) == 2
    assert "not in a git repo" in capsys.readouterr().err
