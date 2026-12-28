"""Recipes made from tldr pages. The pages below are written for these tests: none is copied from tldr-pages."""

import json
from datetime import datetime, timezone

import pytest
from helpers import by_id

from shell_hub import tldr
from shell_hub.cli import main
from shell_hub.store import load, problems, put

FROB = """# frob

> Pack things.
> More information: <https://example.com/frob>.

- [p]ack a file, at a given level:

`frob {{[-p|--pack]}} --level {{5}} {{path/to/box.frob}} {{path/to/file1 path/to/file2 ...}}`

- Delete a box:

`rm {{path/to/box.frob}}`

- Show names only:

`frob list --format '\\{\\{.Name\\}\\}'`

- Pack from a variable:

`frob --pack "$HOME" && echo {{done}}`

- Leave:

`<Ctrl c>`
"""
FROB_FR = """# frob

> Range des choses.

- Range un fichier :

`frob {{[-p|--pack]}} {{chemin/vers/boîte.frob}}`
"""


@pytest.fixture
def site(hub_home, monkeypatch):
    """A tldr repo of our own: {path in it: text}."""
    held = {"pages/common/frob.md": FROB, "pages.fr/common/frob.md": FROB_FR}
    monkeypatch.setattr(tldr, "fetch", lambda url: held.get(url.removeprefix(tldr.RAW + "/")))
    return held


def test_a_page_becomes_recipes(site, hub_home, capsys):
    assert main(["tldr", "frob"]) == 0
    out = capsys.readouterr().out
    assert "4 recipes imported" in out and "1 examples left out" in out and "CC BY 4.0" in out
    recipes = [r for r in load() if tldr.imported(r)]
    assert {r.store for r in recipes} == {"team:tldr"} and problems(recipes) == []
    pack = by_id(recipes, "tldr-frob-pack-level")
    assert pack.intent == "pack a file, at a given level"
    assert pack.variants == {"any": "frob --pack --level {{number}} {{box}} {{file}}"}
    assert pack.params == {"number": {"help": "5", "default": "5"}, "box": {"help": "path/to/box.frob", "quote": True},
                           "file": {"help": "path/to/file1 path/to/file2 ..."}}
    assert pack.needs == {"": ["frob"]} and not pack.verified and not pack.danger
    assert by_id(recipes, "tldr-frob-rm").danger
    assert by_id(recipes, "tldr-frob-list-format-name").variants == {
        "bash": "frob list --format '{{.Name}}'", "pwsh": "frob list --format '{{.Name}}'"}


def test_every_recipe_names_its_page_and_its_licence(site):
    assert main(["tldr", "frob"]) == 0
    for r in [r for r in load() if tldr.imported(r)]:
        for text in ("tldr-pages", "contributors", "CC BY 4.0", tldr.LICENSE, f"{tldr.SEEN_AT}/pages/common/frob.md"):
            assert text in r.notes


def test_the_language_is_the_one_asked_then_the_hubs_then_english(site, monkeypatch, capsys):
    assert main(["tldr", "frob", "--lang", "fr"]) == 0
    assert by_id(load(), "tldr-frob-pack").intent == "Range un fichier"
    assert main(["tldr", "frob"]) == 0  # the page is replaced, not added to
    assert "tldr-frob-pack" not in {r.id for r in load()}
    del site["pages.fr/common/frob.md"]
    monkeypatch.setenv("HUB_LANG", "fr")
    assert main(["tldr", "frob"]) == 0
    assert "4 recettes importées" in capsys.readouterr().out


def test_dry_run_list_and_remove(site, hub_home, capsys):
    assert main(["tldr", "frob", "--dry-run"]) == 0
    assert not tldr.folder().exists()
    assert main(["tldr"]) == 0
    assert "no tldr page imported yet" in capsys.readouterr().out
    assert main(["tldr", "frob"]) == 0
    capsys.readouterr()
    assert main(["tldr"]) == 0
    assert "1 tldr pages imported" in capsys.readouterr().out
    assert main(["tldr", "--remove", "frob"]) == 0
    assert not any(tldr.imported(r) for r in load())
    assert main(["tldr", "--remove", "frob"]) == 1


def test_a_missing_page_does_not_stop_the_others(site, capsys):
    assert main(["tldr", "nowhere", "frob"]) == 1
    said = capsys.readouterr()
    assert "nowhere: no such tldr page" in said.err and "4 recipes imported" in said.out
    assert main(["tldr", "../../etc"]) == 2


def test_the_gate_does_not_count_them(site, hub_home, capsys):
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    (hub_home / "usage.jsonl").write_text(json.dumps({"at": now, "id": "x", "shell": "bash"}) + "\n", encoding="utf-8")
    assert main(["tldr", "frob"]) == 0
    assert main(["export", "tldr-frob-rm", "-o", str(hub_home / "out.yaml")]) == 0
    assert main(["tldr", "--remove", "frob"]) == 0
    assert main(["import", str(hub_home / "out.yaml")]) == 0  # now in the personal store
    assert by_id(load(), "tldr-frob-rm").store == "personal"
    assert main(["add", "mine", "Mine", "--any", "echo 1"]) == 0
    capsys.readouterr()
    assert main(["stats", "--gate"]) == 0
    assert "recipes added   1 " in capsys.readouterr().out


def test_a_changed_one_wins_over_a_new_import(site, capsys):
    assert main(["tldr", "frob"]) == 0
    mine = by_id(load(), "tldr-frob-rm")
    mine.intent = "Mine"
    put(mine)
    assert main(["tldr", "frob"]) == 0
    assert by_id(load(), "tldr-frob-rm").intent == "Mine"


def test_translate_all_leaves_them_alone(site, hub_home, capsys, monkeypatch):
    assert main(["tldr", "frob"]) == 0
    asked = []
    monkeypatch.setattr("shell_hub.translate.propose", lambda r, *_, **__: asked.append(r.id) or "NONE")
    main(["translate", "--all", "--to", "cmd", "--with", "x", "--dry-run"])
    assert asked and not any(i.startswith(tldr.PREFIX) for i in asked)


def test_an_alias_page_sends_to_the_other(site, capsys):
    site["pages/common/fr.md"] = "# fr\n\n> Alias.\n\n- View the original:\n\n`tldr frob`\n"
    assert main(["tldr", "fr"]) == 1
    assert "fr: this page sends to frob" in capsys.readouterr().out


@pytest.mark.parametrize("command, platform, about, expected", [
    ("frob --all {{file}}", "common", "", {"any"}),
    ('frob --say "{{text}}"', "common", "", {"any"}),
    ("frob --say '{{text}}'", "common", "", {"bash", "pwsh"}),
    ("frob a | brof b", "common", "", {"bash", "pwsh"}),
    ("frob a | sort", "common", "", {"bash"}),  # another sort on Windows
    ("frob a > {{file}}", "common", "", {"bash"}),
    ("frob $(brof)", "common", "", {"bash"}),
    ("frob a,b", "common", "", {"bash"}),  # a list in PowerShell
    ("frob -Dkey.sub=1", "common", "", {"bash"}),  # Windows PowerShell cuts it at the dot
    ("2048 {{size}}", "common", "", {"bash"}),
    ('frob "{{a}}"@"{{b}}"', "common", "", {"bash"}),
    ("sudo frob", "common", "", {"bash"}),
    ("ls {{path}}", "common", "", {"bash"}),
    ("frob", "linux", "", {"bash@linux"}),
    ("frob", "osx", "", {"bash@macos"}),
    ("frob /all {{file}}", "windows", "", {"cmd", "pwsh"}),
    ("frob %TEMP%", "windows", "", {"cmd"}),
    ("dir /a", "windows", "", {"cmd"}),
    ("Get-Frob -All", "windows", "", {"pwsh"}),
    ("gfrob", "windows", "This command can only be used through PowerShell.", {"pwsh"}),
])
def test_a_shell_gets_only_what_it_reads(command, platform, about, expected):
    assert set(tldr.spellings(command, platform, about)[0]) == expected


def test_curl_is_the_program_in_powershell():
    found, needs = tldr.spellings("curl {{url}}", "common", own_windows=True)
    assert found == {"any": "curl {{url}}", "pwsh": "curl.exe {{url}}"} and needs == {"": ["curl"]}
    assert set(tldr.spellings("ping {{host}}", "common", own_windows=True)[0]) == {"bash"}


def test_a_value_in_the_place_of_a_program_is_not_needed():
    assert tldr.spellings("frob | {{sum}}", "common")[1] == {"": ["frob"]}


def test_no_network_is_said_plainly(hub_home, monkeypatch, capsys):
    def refuse(*_, **__):
        raise OSError("no route")

    monkeypatch.setattr("urllib.request.urlopen", refuse)
    assert main(["tldr", "frob"]) == 2
    assert "cannot read the tldr pages" in capsys.readouterr().err
