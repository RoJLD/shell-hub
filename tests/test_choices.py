import json
import sys

import pytest

from shell_hub import choices
from shell_hub.store import Recipe, StoreError, problems

PYTHON = sys.executable.replace("\\", "/")


def recipe(**spec):
    return Recipe(id="r", intent="i", variants={"any": "run {{p}}"}, params={"p": spec})


def test_a_fixed_list_is_closed():
    r = recipe(choices=["debug", 3], default="debug")
    assert problems([r]) == []
    assert choices.choices_for(r, "p") == (["debug", "3"], True)
    assert r.render("bash") == "run debug"
    assert r.render("bash", {"p": "3"}) == "run 3"
    with pytest.raises(StoreError, match="takes one of: debug, 3"):
        r.render("bash", {"p": "other"})


def test_a_command_offers_values_and_any_other_is_accepted(tmp_path):
    script = tmp_path / "list.py"
    script.write_text("print('main\\n  dev \\n\\nmain\\n\\x1b[31mred')", encoding="utf-8")
    r = recipe(choices_from=f'"{PYTHON}" "{script.as_posix()}"')
    assert problems([r]) == []
    assert choices.choices_for(r, "p") == (["main", "dev"], False)
    assert r.render("bash", {"p": "other"}) == "run other"


def test_the_command_never_goes_through_a_shell(tmp_path):
    script = tmp_path / "args.py"
    script.write_text("import json, sys\nprint(json.dumps(sys.argv[1:]))", encoding="utf-8")
    found = choices.from_command(f'"{PYTHON}" "{script.as_posix()}" a ; echo $HOME | cat')
    assert json.loads(found[0]) == ["a", ";", "echo", "$HOME", "|", "cat"]


@pytest.mark.parametrize("command", ["no-such-program-here x", f'"{PYTHON}" -c "raise SystemExit(1)"', "'open", ""])
def test_a_command_that_fails_offers_nothing(command):
    assert choices.from_command(command) == []


def test_a_slow_command_is_given_up(monkeypatch):
    monkeypatch.setattr(choices, "TIMEOUT", 0.2)
    assert choices.from_command(f'"{PYTHON}" -c "import time; time.sleep(5)"') == []


@pytest.mark.parametrize("spec, expected", [
    ({"choices": []}, "must be a list"), ({"choices": "a"}, "must be a list"), ({"choices": [True]}, "as text"),
    ({"choices": ["a"], "default": "b"}, "not one of the choices"),
    ({"choices": ["a"], "choices_from": "x"}, "exclude each other"),
    ({"choices_from": "a\nb"}, "on one line"), ({"choices_from": "x --token=abcdef123456"}, "secret"),
    ({"choice": ["a"]}, "unknown key choice"),
])
def test_a_wrong_description_is_reported(spec, expected):
    assert expected in "\n".join(problems([recipe(**spec)]))
