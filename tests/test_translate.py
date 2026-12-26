import io
import sys
import types

import pytest
from helpers import asked, by_id, fake_model, fake_translator

from shell_hub import refused, translate
from shell_hub.cli import main
from shell_hub.secrets import looks_secret
from shell_hub.store import StoreError, load, problems


def test_missing_lists_recipes_without_spelling(hub_home, capsys):
    assert main(["missing", "--shell", "cmd"]) == 0
    out = capsys.readouterr().out
    assert "tail-follow" in out and "port-listen" not in out


def test_clean_strips_fences():
    assert translate.clean("```powershell\nGet-Date\n```\n") == "Get-Date"
    assert translate.clean("  `dir /a`  ") == "dir /a"
    assert translate.clean("echo `date`") == "echo `date`"


def test_prompt_names_intent_params_and_target(hub_home):
    prompt = translate.build_prompt(by_id(load(), "tail-follow"), "cmd")
    assert "Windows cmd.exe" in prompt and "Suivre un journal" in prompt
    assert "{{file}}" in prompt and "tail -n {{lines}} -f {{file}}" in prompt


def test_translate_records_after_yes_and_is_not_verified(hub_home, tmp_path, monkeypatch, capsys):
    answer = "```\npowershell -Command \"Get-Content {{file}} -Wait -Tail {{lines}}\"\n```"
    monkeypatch.setattr("sys.stdin", io.StringIO("y\n"))
    assert main(["translate", "tail-follow", "--to", "cmd", "--with", fake_translator(tmp_path, answer)]) == 0
    recipe = by_id(load(), "tail-follow")
    assert recipe.variants["cmd"] == 'powershell -Command "Get-Content {{file}} -Wait -Tail {{lines}}"'
    assert "cmd" not in recipe.verified
    assert problems(load()) == []


def test_translate_records_nothing_without_yes(hub_home, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("\n"))
    with_ = fake_translator(tmp_path, "type {{file}} & rem {{lines}}")
    assert main(["translate", "tail-follow", "--to", "cmd", "--with", with_]) == 1
    assert "cmd" not in by_id(load(), "tail-follow").variants
    assert main(["translate", "tail-follow", "--to", "cmd", "--with", with_, "--dry-run"]) == 0
    assert capsys.readouterr().out.strip().endswith("type {{file}} & rem {{lines}}")
    assert "cmd" not in by_id(load(), "tail-follow").variants


@pytest.mark.parametrize("answer, reason", [
    ("NONE", "no faithful equivalent"),
    ("type {{file}}", "drops parameters: lines"),
    ("type {{file}} {{lines}} {{extra}}", "does not have: extra"),
    ("type {{file}} {{lines}} --token=abcdef123456", "secret"),
])
def test_translate_refuses_bad_proposals(hub_home, tmp_path, capsys, answer, reason):
    assert main(["translate", "tail-follow", "--to", "cmd", "--with", fake_translator(tmp_path, answer)]) == 2
    assert reason in capsys.readouterr().err
    assert "cmd" not in by_id(load(), "tail-follow").variants


def test_translate_needs_replace_for_an_existing_spelling(hub_home, tmp_path, capsys):
    assert main(["translate", "port-listen", "--to", "cmd", "--with", fake_translator(tmp_path, "x")]) == 2
    assert "--replace" in capsys.readouterr().err


def test_translator_failure_is_reported(hub_home, capsys):
    assert main(["translate", "tail-follow", "--to", "cmd", "--with", "no-such-program-xyz"]) == 2
    assert "not found on PATH" in capsys.readouterr().err


def test_anthropic_translator_request_shape(hub_home, monkeypatch):
    seen = {}

    class Messages:
        def create(self, **kwargs):
            seen.update(kwargs)
            return types.SimpleNamespace(stop_reason="end_turn", content=[
                types.SimpleNamespace(type="thinking", thinking=""),
                types.SimpleNamespace(type="text", text="more +{{lines}} {{file}}"),
            ])

    class Error(Exception):
        pass

    fake = types.SimpleNamespace(
        Anthropic=lambda: types.SimpleNamespace(beta=types.SimpleNamespace(messages=Messages())),
        AuthenticationError=Error, RateLimitError=Error, APIStatusError=Error, APIConnectionError=Error,
    )
    monkeypatch.setitem(sys.modules, "anthropic", fake)
    monkeypatch.delenv("HUB_TRANSLATOR", raising=False)
    monkeypatch.delenv("HUB_MODEL", raising=False)
    assert translate.default_translator() == "anthropic"
    assert translate.propose(by_id(load(), "tail-follow"), "cmd") == "more +{{lines}} {{file}}"
    assert seen["model"] == "claude-opus-5-6" and seen["fallbacks"] == "default"
    assert "thinking" not in seen and seen["output_config"] == {"effort": "low"}


def test_translate_says_it_is_waiting(hub_home, tmp_path, capsys):
    with_ = fake_translator(tmp_path, "type {{file}} & rem {{lines}}")
    assert main(["translate", "tail-follow", "--to", "cmd", "--with", with_, "--dry-run"]) == 0
    err = capsys.readouterr().err
    assert "hub: asking" in err and "up to 180 seconds" in err


def test_clean_drops_what_a_reasoning_model_writes_first():
    assert translate.clean("Thinking...\nThe user wants\n\n...done thinking.\n\ndir /a\n") == "dir /a"
    assert translate.clean("<think>\nhm\n</think>\n\n```\ndir /a\n```") == "dir /a"


def test_a_secret_is_never_sent(hub_home):
    with pytest.raises(StoreError, match="nothing was sent"):
        translate.ask_model("curl --token abcdef123456", "no-such-program-xyz")


def test_no_seed_question_looks_like_a_secret(hub_home):
    for recipe in load():
        assert not looks_secret(translate.build_prompt(recipe, "nu")), recipe.id


def test_translate_refuses_a_command_its_shell_cannot_read(hub_home, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("shell_hub.syntax.check", lambda command, shell: ([], [f"{shell} cannot read it: oops"]))
    with_ = fake_translator(tmp_path, "type {{file}} & rem {{lines}}")
    assert main(["translate", "tail-follow", "--to", "cmd", "--with", with_]) == 2
    assert "cannot read it: oops" in capsys.readouterr().err


def test_translate_refuses_hidden_characters(hub_home, tmp_path, capsys):
    with_ = fake_model(tmp_path, {"Translate": "type {{file}} \u202e {{lines}}"})
    assert main(["translate", "tail-follow", "--to", "cmd", "--with", with_]) == 2
    assert "does not show" in capsys.readouterr().err


def test_a_dangerous_spelling_marks_the_recipe(hub_home, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("y\n"))
    with_ = fake_translator(tmp_path, "del {{file}} & rem {{lines}}")
    assert main(["translate", "tail-follow", "--to", "cmd", "--with", with_]) == 0
    assert "careful: this command deletes" in capsys.readouterr().err
    assert by_id(load(), "tail-follow").danger


def test_a_refused_proposal_does_not_come_back(hub_home, tmp_path, monkeypatch, capsys):
    ask = ["translate", "tail-follow", "--to", "cmd", "--with", fake_model(tmp_path, {"Translate": "type {{file}} {{lines}}"})]
    monkeypatch.setattr("sys.stdin", io.StringIO("n\n"))
    assert main(ask) == 1
    assert refused.commands("tail-follow", "cmd") == ["type {{file}} {{lines}}"]
    assert main(ask) == 2
    assert "already refused" in capsys.readouterr().err
    first, second = asked(tmp_path)
    assert "A person refused" not in first
    assert "find another way:\ntype {{file}} {{lines}}\n" in second
    monkeypatch.setattr("sys.stdin", io.StringIO("y\n"))
    assert main([*ask, "--retry"]) == 0


def test_enter_refuses_nothing(hub_home, tmp_path, monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO("\n"))
    with_ = fake_translator(tmp_path, "type {{file}} {{lines}}")
    assert main(["translate", "tail-follow", "--to", "cmd", "--with", with_]) == 1
    assert refused.commands("tail-follow", "cmd") == []


def _missing_in_cmd():
    return [r for r in load() if r.variant_for("cmd") is None]


def test_translate_all_reviews_each_missing_spelling(hub_home, tmp_path, monkeypatch, capsys):
    missing = _missing_in_cmd()
    ids = [r.id for r in missing]
    assert "tail-follow" in ids and "disk-usage" in ids and "json-field" in ids and len(ids) >= 5
    answers = {f"for: {r.intent}\n": "rem " + " ".join("{{" + p + "}}" for p in r.params) for r in missing}
    answers[f"for: {by_id(missing, 'json-field').intent}\n"] = "NONE"
    with_ = fake_model(tmp_path, answers)
    kept = [i for i in ids if i != "json-field"]
    monkeypatch.setattr("sys.stdin", io.StringIO("y\nn\n" + "\n" * len(ids)))
    assert main(["translate", "--all", "--to", "cmd", "--with", with_]) == 0
    out = capsys.readouterr()
    assert f"1 recorded, 1 refused, 1 without a usable proposal, {len(ids) - 3} left for later" in out.out
    assert "json-field: the model found no faithful equivalent" in out.err
    assert "cmd" in by_id(load(), kept[0]).variants and "cmd" not in by_id(load(), kept[1]).variants
    assert problems(load()) == []

    # The recipe without an equivalent is not asked about again, unless told to.
    before = len(asked(tmp_path))
    assert main(["translate", "--all", "--to", "cmd", "--with", with_, "--dry-run"]) == 0
    assert "1 left out" in capsys.readouterr().err
    assert len(asked(tmp_path)) - before == len(ids) - 2
    before = len(asked(tmp_path))
    assert main(["translate", "--all", "--to", "cmd", "--with", with_, "--dry-run", "--retry"]) == 0
    assert len(asked(tmp_path)) - before == len(ids) - 1


def test_no_equivalent_holds_for_one_translator_only(hub_home):
    refused.remember_no_equivalent("tail-follow", "cmd", "a small one")
    assert refused.no_equivalent("tail-follow", "cmd", "a small one")
    assert not refused.no_equivalent("tail-follow", "cmd", "a better one")


def test_the_error_of_a_translator_is_shown_without_its_escapes(hub_home, tmp_path):
    script = tmp_path / "broken.py"
    script.write_text("import sys\nsys.stderr.write('\\x1b[?25l\\x1b[1Gwait\\x1b[K\\nError: aborted')\nsys.exit(1)\n")
    with pytest.raises(StoreError) as caught:
        translate.ask_model("x", f'"{sys.executable}" "{script}"')
    assert str(caught.value) == "the translator failed (1): Error: aborted"


def test_translate_all_can_be_left(hub_home, tmp_path, monkeypatch, capsys):
    before = len(_missing_in_cmd())
    answers = {f"for: {r.intent}\n": "rem " + " ".join("{{" + p + "}}" for p in r.params) for r in _missing_in_cmd()}
    monkeypatch.setattr("sys.stdin", io.StringIO("q\n"))
    assert main(["translate", "--all", "--to", "cmd", "--with", fake_model(tmp_path, answers)]) == 1
    assert f"{before} left for later" in capsys.readouterr().out
    assert len(_missing_in_cmd()) == before


def test_translate_all_survives_one_failure_and_stops_when_all_fail(hub_home, tmp_path, capsys):
    one = by_id(load(), "tail-follow")
    with_ = fake_model(tmp_path, {f"for: {one.intent}\n": "rem {{file}} {{lines}}"})
    assert main(["translate", "--all", "--to", "cmd", "--with", with_, "--dry-run"]) == 0
    out = capsys.readouterr()
    assert out.out.split() == ["tail-follow", "rem", "{{file}}", "{{lines}}"]
    assert "the translator failed" in out.err
    assert main(["translate", "--all", "--to", "cmd", "--with", "no-such-program-xyz"]) == 2


@pytest.mark.parametrize("argv", [["--to", "cmd"], ["tail-follow", "--all", "--to", "cmd"],
                                  ["--all", "--replace", "--to", "cmd"]])
def test_translate_wants_one_recipe_or_all(hub_home, argv, capsys):
    assert main(["translate", *argv]) == 2


def _put(**changes):
    from shell_hub.store import Recipe, put
    put(Recipe(**{"id": "mine", "intent": "essai", "variants": {"bash": "ls"}, **changes}))


def test_translate_a_seed_makes_a_personal_recipe(hub_home, tmp_path, monkeypatch):
    before = by_id(load(), "tail-follow")
    assert before.store == "seeds"
    seed_file = before.source.read_bytes()
    monkeypatch.setattr("sys.stdin", io.StringIO("y\n"))
    with_ = fake_translator(tmp_path, "type {{file}} {{lines}}")
    assert main(["translate", "tail-follow", "--to", "cmd", "--with", with_]) == 0
    after = by_id(load(), "tail-follow")
    assert after.store == "personal" and "cmd" in after.variants and before.source.read_bytes() == seed_file


def test_a_replaced_spelling_loses_its_mark_and_no_other(hub_home, tmp_path, monkeypatch):
    _put(variants={"bash": "ls", "bash@macos": "ls -G", "pwsh": "dir"}, verified=["bash", "zsh", "bash@macos", "pwsh"])
    monkeypatch.setattr("sys.stdin", io.StringIO("y\n"))
    monkeypatch.setenv("HUB_SYSTEM", "macos")
    with_ = fake_translator(tmp_path, "ls -a")
    assert main(["translate", "mine", "--to", "bash", "--replace", "--with", with_]) == 0
    recipe = by_id(load(), "mine")
    assert recipe.variants["bash"] == "ls -a" and recipe.verified == ["bash@macos", "pwsh"]


def test_an_empty_spelling_is_neither_sent_nor_missing(hub_home, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HUB_SYSTEM", "windows")
    _put(variants={"bash": "ls", "bash@windows": ""})
    assert "[bash@windows]" not in translate.build_prompt(by_id(load(), "mine"), "cmd")
    with_ = fake_model(tmp_path, {"Translate": "true"})
    main(["translate", "--all", "--to", "bash", "--with", with_, "--dry-run"])
    assert "mine" not in capsys.readouterr().out
