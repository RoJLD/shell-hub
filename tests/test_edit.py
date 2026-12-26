"""hub edit, rm, mv, add --last, export and import."""

import io
import sys

import pytest
from helpers import by_id

from shell_hub.cli import main
from shell_hub.commands.add import last_command
from shell_hub.store import load, problems


def answer(monkeypatch, text):
    monkeypatch.setattr("sys.stdin", io.StringIO(text))


@pytest.fixture
def editor(tmp_path, monkeypatch):
    """An editor that replaces one text by another, once for each pair given."""
    def use(*pairs):
        script = tmp_path / "fake editor.py"
        state = tmp_path / "turn"
        state.write_text("0", encoding="utf-8")
        script.write_text(
            "import pathlib, sys\n"
            f"state = pathlib.Path({str(state)!r}); turn = int(state.read_text()); state.write_text(str(turn + 1))\n"
            f"old, new = {list(pairs)!r}[turn]\n"
            "f = pathlib.Path(sys.argv[-1]); f.write_text(f.read_text(encoding='utf-8').replace(old, new), encoding='utf-8')\n",
            encoding="utf-8")
        monkeypatch.delenv("VISUAL", raising=False)
        monkeypatch.setenv("EDITOR", f'"{sys.executable}" "{script}"')
    return use


def add(recipe_id="mine", *more):
    assert main(["add", recipe_id, "Une recette", "--any", "run it", *more]) == 0


def test_edit_changes_your_recipe_and_drops_a_stale_mark(hub_home, editor, capsys):
    add()
    assert main(["verify", "mine", "--shell", "bash"]) == 0
    editor(("run it", "run that"))
    assert main(["edit", "mine"]) == 0
    recipe = by_id(load(), "mine")
    assert recipe.variants == {"any": "run that"} and recipe.verified == []
    assert "no longer verified in bash" in capsys.readouterr().out


def test_edit_a_seed_makes_it_yours(hub_home, editor):
    editor(("HEAD~1", "HEAD~2"))
    assert main(["edit", "git-undo-last-commit"]) == 0
    recipe = by_id(load(), "git-undo-last-commit")
    assert recipe.store == "personal" and recipe.hides == ["seeds"] and "HEAD~2" in recipe.render("bash")
    assert main(["rm", "git-undo-last-commit"]) == 0
    assert "HEAD~1" in by_id(load(), "git-undo-last-commit").render("bash")


def test_edit_asks_again_after_a_mistake(hub_home, editor, monkeypatch):
    add()
    editor(("run it", "run {{it}}"), ("{{it}}", "well"))
    answer(monkeypatch, "y\n")
    assert main(["edit", "mine"]) == 0
    assert by_id(load(), "mine").render("bash") == "run well"


def test_edit_keeps_the_text_when_given_up(hub_home, editor, monkeypatch, capsys):
    add()
    editor(("run it", "run {{it}}"))
    answer(monkeypatch, "n\n")
    assert main(["edit", "mine"]) == 2
    assert "your text is in" in capsys.readouterr().err
    assert by_id(load(), "mine").render("bash") == "run it"


def test_edit_without_a_change_writes_nothing(hub_home, editor):
    editor(("nothing like this", ""))
    assert main(["edit", "kill-pid"]) == 0
    assert by_id(load(), "kill-pid").store == "seeds"


def test_rm_hides_a_seed_and_brings_it_back(hub_home):
    assert main(["rm", "kill-pid"]) == 0
    assert "kill-pid" not in [r.id for r in load()]
    assert main(["check"]) == 0  # other seeds point to it
    assert main(["rm", "--undo", "kill-pid"]) == 0
    assert by_id(load(), "kill-pid")
    assert main(["rm", "kill-nothing"]) == 2


def test_mv_renames_moves_and_follows_links(hub_home):
    add("mine")
    add("other", "--see-also", "mine")
    assert main(["mv", "mine", "yours", "--file", "work"]) == 0
    recipes = load()
    assert by_id(recipes, "yours").source.name == "work.yaml"
    assert "mine" not in [r.id for r in recipes]
    assert by_id(recipes, "other").see_also == ["yours"]
    assert main(["mv", "yours", "--file", "local"]) == 0
    assert by_id(load(), "yours").source.name == "local.yaml"
    assert main(["mv", "yours", "other"]) == 2
    assert main(["mv", "yours", "Not An Id"]) == 2
    assert main(["mv", "yours", "--file", "../../out"]) == 2
    assert by_id(load(), "yours")
    assert main(["mv", "kill-pid", "tuer"]) == 0
    recipes = load()
    assert by_id(recipes, "tuer").store == "personal" and "kill-pid" not in [r.id for r in recipes]
    assert problems(recipes) == []


@pytest.mark.parametrize("shell, content, expected", [
    ("bash", b"ls\n#1700000000\ngit push --tags\nhub add x y --last\n", "git push --tags"),
    ("zsh", b": 1700000000:0;ls\n: 1700000001:0;echo one\\\ntwo\n", "echo one\ntwo"),
    ("zsh", b": 1700000000:0;echo \xc3\x83\x89\n", "echo é"),
    ("pwsh", b"ls\r\nGet-Item a |`\r\n  Format-List\r\nhub find x\r\n", "Get-Item a |\n  Format-List"),
    ("fish", b"- cmd: git push\n  when: 1700000000\n- cmd: hub find x\n  when: 1700000001\n", "git push"),
    ("nu", b"ls | first 3\nhub find x\n", "ls | first 3"),
    ("bash", b"\n", None),
])
def test_last_command(tmp_path, shell, content, expected):
    path = tmp_path / "history"
    path.write_bytes(content)
    assert last_command(path, shell) == expected


def test_add_last_replaces_values_by_parameters(hub_home, tmp_path, monkeypatch, capsys):
    path = tmp_path / "history"
    path.write_text("serve --port 80 --name 8080\n", encoding="utf-8")
    call = ["add", "serve", "Servir", "--last", "--shell", "bash", "--history-file", str(path), "-p", "port=80"]
    answer(monkeypatch, "\n")
    assert main(call) == 2
    answer(monkeypatch, "y\n")
    assert main(call) == 0
    assert by_id(load(), "serve").variants == {"bash": "serve --port {{port}} --name 8080"}
    path.write_text("curl --token=abcdef123456 https://example.com\n", encoding="utf-8")
    call[1] = "leak"
    assert main([*call, "-y"]) == 2
    seen = capsys.readouterr()
    assert "abcdef123456" not in seen.out + seen.err


def test_add_takes_every_field(hub_home, capsys):
    add("full", "--pwsh", "run {{level}} {{path}}", "-p", "level=a", "--choices", "level=a,b", "-p", "path=",
        "--quote", "path", "--alias", "plein", "--see-also", "kill-pid", "--needs", "git")
    recipe = by_id(load(), "full")
    assert recipe.fixed_choices("level") == ["a", "b"] and recipe.params["path"] == {"quote": True}
    assert recipe.aliases == ["plein"] and recipe.needs == {"": ["git"]}
    assert main(["add", "kill-pid", "x", "--any", "x"]) == 2
    assert "hub edit kill-pid" in capsys.readouterr().err


def test_export_then_import_elsewhere(hub_home, tmp_path, monkeypatch, capsys):
    add("one", "-t", "x")
    add("two")
    assert main(["verify", "one", "--shell", "bash"]) == 0
    file = tmp_path / "set.yaml"
    assert main(["export", "-o", str(file)]) == 0
    assert main(["export", "-o", str(file)]) == 2  # never over a file without --force
    monkeypatch.setenv("HUB_HOME", str(tmp_path / "elsewhere"))
    assert main(["import", str(file), "--dry-run"]) == 0
    assert "one" not in [r.id for r in load()]
    assert main(["import", str(file)]) == 0
    recipes = load()
    assert by_id(recipes, "one").verified == [] and by_id(recipes, "two")
    capsys.readouterr()
    assert main(["export", "-t", "x"]) == 0
    assert "one" in (out := capsys.readouterr().out) and "two" not in out


def test_import_replaces_nothing_unasked_and_refuses_what_is_unsafe(hub_home, tmp_path, capsys):
    file = tmp_path / "in.yaml"
    file.write_text("- {id: kill-pid, intent: autre, variants: {any: other}}\n", encoding="utf-8")
    assert main(["import", str(file)]) == 0
    assert by_id(load(), "kill-pid").store == "seeds"
    assert main(["import", str(file), "--replace"]) == 0
    assert by_id(load(), "kill-pid").intent == "autre"
    for text, reason in (
        ("- {id: a, intent: a, variants: {any: 'x --token=abcdef123456'}}\n", "secret"),
        ("- {id: a, intent: a, variants: {any: 'x {{p}}'}, params: {p: {choices_from: ls}}}\n", "--allow-commands"),
        ('- {id: a, intent: a, variants: {any: "x\\e[2K"}}\n', "control character"),
    ):
        file.write_text(text, encoding="utf-8")
        assert main(["import", str(file)]) == 2
        assert reason in capsys.readouterr().err
    assert "a" not in [r.id for r in load()]
