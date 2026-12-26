import io
import sys
import types

import pytest
from helpers import by_id, fake_translator

from shell_hub import translate
from shell_hub.cli import main
from shell_hub.store import load, problems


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
