import io
import json

import pytest
import yaml
from helpers import asked, by_id, fake_model

from shell_hub import ask, refused
from shell_hub.cli import main
from shell_hub.store import StoreError, load, problems

INTENT = "Compter les fichiers d'un dossier"
ANSWER = {
    "id": "count-files",
    "tags": ["fichiers", "compter"],
    "params": {"path": {"help": "Dossier", "default": ".", "quote": True}, "unused": {"help": "x"}},
    "variants": {
        "bash": "find {{path}} -type f | wc -l",
        "pwsh": "(Get-ChildItem {{path}} -Recurse -File).Count",
        "cmd": "dir /s /a-d /b {{path}} | find /c /v \"\"",
    },
    "danger": False,
    "notes": "",
}


@pytest.fixture(autouse=True)
def in_bash(hub_home, monkeypatch):
    monkeypatch.setenv("HUB_SHELL", "bash")


def with_answer(tmp_path, answer=None, **changes):
    text = answer if answer is not None else "```json\n" + json.dumps({**ANSWER, **changes}) + "\n```"
    return ["--with", fake_model(tmp_path, {"command recipe": text})]


def test_ask_records_after_yes_and_is_not_verified(hub_home, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("y\n"))
    assert main(["ask", *INTENT.split(), *with_answer(tmp_path)]) == 0
    recipe = by_id(load(), "count-files")
    assert recipe.intent == INTENT and list(recipe.variants) == ["bash", "pwsh", "cmd"]
    assert recipe.params == {"path": {"default": ".", "help": "Dossier", "quote": True}}
    assert recipe.verified == [] and not recipe.danger and recipe.source.name == "local.yaml"
    assert recipe.render("bash", {"path": "a b"}) == 'find "a b" -type f | wc -l'
    assert problems(load()) == []


def test_ask_records_nothing_without_yes(hub_home, tmp_path, monkeypatch, capsys):
    before = len(load())
    monkeypatch.setattr("sys.stdin", io.StringIO("\n"))
    assert main(["ask", INTENT, *with_answer(tmp_path)]) == 1
    assert main(["ask", INTENT, *with_answer(tmp_path), "--dry-run"]) == 0
    printed = yaml.safe_load(capsys.readouterr().out.split("nothing recorded\n")[-1])
    assert printed[0]["id"] == "count-files" and len(load()) == before


def test_ask_leaves_out_a_bad_spelling_and_keeps_the_rest(hub_home, tmp_path, capsys):
    variants = {"bash": "find {{path}} | wc -l", "pwsh": "Get-ChildItem", "cmd": "rem {{path}} --token=abcdef123456"}
    assert main(["ask", INTENT, *with_answer(tmp_path, variants=variants), "--dry-run"]) == 0
    out = capsys.readouterr()
    assert list(yaml.safe_load(out.out)[0]["variants"]) == ["bash"]
    assert "pwsh: its parameters are not those of the other spellings" in out.err and "cmd: the proposal looks" in out.err


def test_ask_keeps_the_parameters_most_spellings_use(hub_home, tmp_path, capsys):
    variants = {"bash": "ls", "pwsh": "Get-ChildItem {{path}}", "cmd": "dir {{path}}"}
    assert main(["ask", INTENT, *with_answer(tmp_path, variants=variants), "--dry-run"]) == 0
    assert list(yaml.safe_load(capsys.readouterr().out)[0]["variants"]) == ["pwsh", "cmd"]


def test_ask_marks_danger_even_when_the_model_does_not(hub_home, tmp_path, capsys):
    assert main(["ask", "vider", *with_answer(tmp_path, variants={"bash": "rm -rf {{path}}"}), "--dry-run"]) == 0
    assert yaml.safe_load(capsys.readouterr().out)[0]["danger"] is True


def test_ask_does_not_reuse_an_id(hub_home, tmp_path, capsys):
    assert main(["ask", INTENT, *with_answer(tmp_path, id="ps-list"), "--dry-run"]) == 0
    assert yaml.safe_load(capsys.readouterr().out)[0]["id"] == "ps-list-2"


@pytest.mark.parametrize("answer, reason", [
    ("NONE", "found no command"),
    ("Here you go: ls", "not the JSON"),
    ("[1]", "not the JSON"),
    ('{"variants": {}}', "no usable spelling"),
    ('{"variants": ["ls"]}', "no usable spelling"),
])
def test_ask_refuses_an_answer_it_cannot_use(hub_home, tmp_path, capsys, answer, reason):
    assert main(["ask", INTENT, *with_answer(tmp_path, answer)]) == 2
    assert reason in capsys.readouterr().err


def test_a_refused_recipe_does_not_come_back(hub_home, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("n\n"))
    assert main(["ask", INTENT, *with_answer(tmp_path)]) == 1
    assert refused.commands(ask.about(INTENT.upper()), "bash") == [ANSWER["variants"]["bash"]]
    assert main(["ask", INTENT, *with_answer(tmp_path)]) == 2
    assert "already refused" in capsys.readouterr().err
    assert ANSWER["variants"]["pwsh"] in ask.build_prompt(INTENT, ["bash", "pwsh"])
    assert main(["ask", INTENT, *with_answer(tmp_path), "--retry", "--dry-run"]) == 0


def test_ask_says_what_the_store_already_has(hub_home, tmp_path, capsys):
    assert main(["ask", "compter les lignes", *with_answer(tmp_path), "--dry-run"]) == 0
    assert "already in the store: count-lines" in capsys.readouterr().err


def test_ask_never_sends_a_secret(hub_home, tmp_path, capsys):
    assert main(["ask", "curl with --token abcdef123456", *with_answer(tmp_path)]) == 2
    assert "nothing was sent" in capsys.readouterr().err
    assert asked(tmp_path) == []


def test_read_answer_survives_odd_types():
    odd = {"id": 7, "tags": "x", "params": ["path"], "variants": {"bash": "ls {{path}}"}, "danger": "no", "notes": []}
    recipe, _, _ = ask.read_answer(json.dumps(odd), "lister", ["bash"], set())
    assert recipe.id == "7" and recipe.params == {"path": {}} and recipe.tags == [] and not recipe.danger
    with pytest.raises(StoreError):
        ask.read_answer("{", "x", ["bash"], set())


def test_default_shells():
    assert ask.default_shells("pwsh") == ["pwsh", "bash", "cmd"]
    assert ask.default_shells("zsh") == ["bash", "pwsh", "cmd"]
    assert ask.default_shells("fish") == ["fish", "bash", "pwsh", "cmd"]
