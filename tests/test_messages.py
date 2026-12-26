import re
import shlex

import pytest

from shell_hub import messages
from shell_hub.cli import build_parser, main

NAMES = re.compile(r"\{(\w*)\}")


def subparsers(parser):
    return next(a.choices for a in parser._actions if getattr(a, "choices", None))


@pytest.mark.parametrize("value, expected", [
    ("fr", "fr"), ("FR", "fr"), ("fr_FR.UTF-8", "fr"), ("fr-CA", "fr"), ("en", "en"), ("", "en"), ("de", "en"),
    ("fresh", "en"),
])
def test_language_comes_from_hub_lang(monkeypatch, value, expected):
    monkeypatch.setenv("HUB_LANG", value)
    assert messages.language() == expected


def test_a_text_is_filled_in_and_falls_back_to_english(monkeypatch):
    monkeypatch.setitem(messages.FRENCH, "added {id}", "{id} ajoutée")
    assert messages.t("added {id}", id="a") == "added a"
    monkeypatch.setenv("HUB_LANG", "fr")
    assert messages.t("added {id}", id="a") == "a ajoutée"
    assert messages.t("never translated {id}", id="a") == "never translated a"
    assert messages.t("a brace {{path}} stays without values") == "a brace {{path}} stays without values"


def test_a_translation_keeps_the_names_of_its_text():
    for english, french in messages.FRENCH.items():
        assert sorted(NAMES.findall(english)) == sorted(NAMES.findall(french)), english


@pytest.mark.parametrize("name", sorted(messages.EXAMPLES))
def test_every_example_is_a_command_line_the_hub_accepts(name):
    parser = build_parser()
    assert name in subparsers(parser)
    for line, comment in messages.EXAMPLES[name]:
        assert comment in messages.FRENCH
        found = re.fullmatch(r'eval "\$\((.*)\)"', line)
        words = shlex.split(found.group(1) if found else line)
        assert words[0] == "hub"
        assert parser.parse_args(words[1:]).command == name


@pytest.mark.parametrize("language, usage, examples, summary", [
    ("en", "usage: hub find", "Examples:", "search recipes"),
    ("fr", "usage : hub find", "Exemples :", "cherche des recettes"),
])
def test_help_in_both_languages(monkeypatch, capsys, language, usage, examples, summary):
    monkeypatch.setenv("HUB_LANG", language)
    with pytest.raises(SystemExit):
        main(["find", "--help"])
    out = capsys.readouterr().out
    assert usage in out and examples in out and summary in out and "  hub find port" in out


def test_a_command_keeps_the_examples_it_writes_itself():
    parser = build_parser()
    find = subparsers(parser)["find"]
    find.epilog = "mine"
    messages.dress(parser)
    assert find.epilog == "mine"


def test_untranslated_lists_the_texts_without_french(tmp_path):
    (tmp_path / "a.py").write_text('t("options")\nt("brand new {x}", x=1)\n', encoding="utf-8")
    assert messages.untranslated(tmp_path) == ["a.py:2: brand new {x}"]
