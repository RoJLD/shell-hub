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


def test_every_text_has_its_french():
    assert messages.untranslated() == []


def test_a_french_text_keeps_the_placeholders_and_the_commands_of_the_english_one():
    fields = re.compile(r"(?<!\{)\{\w+[^{}]*\}(?!\})")
    commands = re.compile(r"`(hub [a-z]+)|(--[a-z][a-z-]+)")
    for english, french in messages.FRENCH.items():
        assert set(fields.findall(english)) == set(fields.findall(french)), english
        assert set(commands.findall(english)) == set(commands.findall(french)), english
        assert english[:1].isspace() == french[:1].isspace() and english[-1:] == " " or french[-1:] != " ", english


def test_a_french_secret_is_still_named_a_secret():
    # `hub add --force` and `hub export` look for this word in the problems they are given
    for english, french in messages.FRENCH.items():
        if "secret" in english:
            assert "secret" in french, english


def test_a_session_in_french(hub_home, capsys, monkeypatch):
    monkeypatch.setenv("HUB_LANG", "fr")
    assert main(["add", "mine", "Dire bonjour", "--any", "echo {{who}}", "-p", "who=toi"]) == 0
    assert main(["show", "mine"]) == 0
    assert main(["verify", "mine", "--shell", "bash"]) == 0
    assert main(["check"]) == 0
    assert main(["doctor", "--shell", "bash"]) == 0
    assert main(["show", "nowhere"]) == 2
    said = capsys.readouterr()
    for text in ("mine ajoutée à", "paramètre who : par défaut toi", "non vérifiée", "mine : vérifiée dans bash",
                 "0 problèmes", "contrôle du magasin"):
        assert text in said.out
    assert said.err == "hub: aucune recette avec l'id nowhere\n"


def test_a_secret_is_refused_in_french_and_force_still_works(hub_home, capsys, monkeypatch):
    monkeypatch.setenv("HUB_LANG", "fr")
    line = ["add", "leak", "Fuite", "--any", "curl --token abcdef123456"]
    assert main(line) == 2
    assert "semble contenir un secret" in capsys.readouterr().err
    assert main([*line, "--force"]) == 0
    assert main(["export", "leak"]) == 2


def test_the_lines_of_the_update_window_are_plain_ascii(monkeypatch):
    monkeypatch.setenv("HUB_LANG", "fr")
    for text in ("Waiting for hub to end...", "The update failed: the lines above say why.",
                 "Done. Run hub init once to finish."):
        said = messages.t(text)
        assert said != text and said.isascii() and not set(said) & set("()&|<>%^\"")
