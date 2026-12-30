import subprocess
import sys

import pytest
from helpers import by_id

from shell_hub.cli import main
from shell_hub.store import (
    PLAIN_FORMAT,
    Recipe,
    StoreError,
    load,
    load_file,
    lookup,
    problems,
    quoted,
    save_file,
    usable,
)


def write(home, name, text, folder="recipes"):
    path = home / folder / f"{name}.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


ONE = "- {{id: {0}, intent: {1}, variants: {{any: run-{1}}}}}\n"


def test_seeds_are_valid(hub_home):
    recipes = load()
    assert len(recipes) >= 30
    assert problems(recipes) == []


def test_init_leaves_your_files_alone(hub_home):
    mine = "# a comment\n- {id: mine, intent: i, variants: {any: x}}\n"
    path = write(hub_home, "git", mine)
    assert main(["init"]) == 0
    assert path.read_text(encoding="utf-8") == mine
    assert [p.name for p in path.parent.iterdir()] == ["git.yaml"]


def test_render_fills_params_and_leaves_other_braces(hub_home):
    recipes = load()
    assert by_id(recipes, "port-listen").render("pwsh", {"port": "3000"}).startswith(
        "Get-NetTCPConnection -LocalPort 3000"
    )
    assert "{{.Names}}" in by_id(recipes, "docker-ps").render("bash")
    assert by_id(recipes, "alias-create").render("pwsh") == "function gs { git status @args }"


def test_render_needs_a_value_without_default(hub_home):
    with pytest.raises(StoreError):
        by_id(load(), "kill-pid").render("bash")


def test_shell_fallback(hub_home):
    recipes = load()
    assert by_id(recipes, "list-hidden").variant_for("zsh")[0] == "bash"
    assert by_id(recipes, "git-log-graph").variant_for("cmd")[0] == "any"
    assert by_id(recipes, "reload-profile").variant_for("zsh")[0] == "zsh"
    assert by_id(recipes, "wsl-list").variant_for("bash") is None


def test_problems_are_reported():
    bad = [
        Recipe(id="Bad Id", intent="", variants={"tcsh": "x {{p}}"}, params={"q": {}}),
        Recipe(id="dup", intent="i", variants={"any": "x"}),
        Recipe(id="dup", intent="i", variants={"any": "x"}),
    ]
    text = "\n".join(problems(bad))
    for expected in ("id must be", "intent is empty", "unknown shell tcsh", "p is used but not declared",
                     "q is declared but not used", "id already used"):
        assert expected in text


def test_add_verify_and_secret_refusal(hub_home, capsys):
    assert main(["add", "pytest-last", "Relancer les tests en échec", "--any", "pytest --lf -x {{path}}",
                 "-p", "path=tests", "-t", "python"]) == 0
    recipe = by_id(load(), "pytest-last")
    assert recipe.render("pwsh") == "pytest --lf -x tests"
    assert main(["verify", "pytest-last", "--shell", "pwsh"]) == 0
    assert by_id(load(), "pytest-last").verified == ["pwsh"]
    assert main(["add", "pytest-last", "again", "--any", "x"]) == 2
    assert main(["add", "leak", "Appel", "--bash", "curl --token=abcdef123456 https://example.com"]) == 2
    assert problems(load()) == []


def test_seeds_verified_marks_match_the_smoke_run(hub_home):
    recipes = load()
    assert set(by_id(recipes, "list-hidden").verified) >= {"bash", "pwsh", "cmd"}
    assert set(by_id(recipes, "wsl-list").verified) == {"pwsh", "cmd"}  # seen in the CI job terminals-windows


PLAIN = [
    ("pwsh", r"C:\Temp\a.log", r"C:\Temp\a.log"),
    ("pwsh", r"un dossier\été.txt", r'"un dossier\été.txt"'),
    ("pwsh", r"$env:TEMP\a b.txt", r'"$env:TEMP\a b.txt"'),
    ("pwsh", "a,b.txt", '"a,b.txt"'),
    ("pwsh", "l\u2019ete.txt", '"l\u2019ete.txt"'),
    ("pwsh", r"{abc}\c.log", r'"{abc}\c.log"'),
    ("pwsh", "#n.txt", '"#n.txt"'),
    ("cmd", "a b.txt", '"a b.txt"'),
    ("bash", "a b.txt", '"a b.txt"'),
    ("bash", "l'été.txt", '"l\'été.txt"'),
    ("bash", "l'été d'hiver.txt", '"l\'été d\'hiver.txt"'),
    ("bash", "~/a b.txt", '~/"a b.txt"'),
    ("bash", "~/a.txt", "~/a.txt"),
    ("bash", "*.log", "*.log"),
    ("bash", "*.{log,txt}", "*.{log,txt}"),
    ("bash", "#n.txt", '"#n.txt"'),
    ("bash", r"C:\Temp\a.log", r'"C:\Temp\a.log"'),
    ("bash", r"C:\Temp\[x]", r'"C:\Temp\[x]"'),
    ("bash", r"\\serveur\#x", r'"\\\\serveur\#x"'),
    ("bash", "src tests", '"src tests"'),  # one path: several are written between quotes, each its own
    ("pwsh", "(copie 1).txt", '"(copie 1).txt"'),
    ("nu", "un dossier", "'un dossier'"),
    ("nu", r"C:\un dossier\a.txt", r"'C:\un dossier\a.txt'"),
    ("nu", r"l'été\a b", r'''"l'été\\a b"'''),
    ("nu", r"C:\Temp\a.log", r"C:\Temp\a.log"),
]


TRAILING_BACKSLASH = [
    ("cmd", "un dossier\\", '"un dossier"'),
    ("pwsh", "un dossier\\", '"un dossier"'),
    ("bash", "C:\\un dossier\\", '"C:\\un dossier"'),
    ("bash", "C:\\\\w\\\\x\\\\", '"C:\\\\w\\\\x"'),
    ("bash", "C:\\", '"C:\\\\"'),
    ("bash", r"\\serveur\part", r'"\\\\serveur\part"'),
]


ADDRESS = [
    ("cmd", "https://example.com/?a=1&b=2", '"https://example.com/?a=1&b=2"'),
    ("bash", "https://example.com/?$top=5&b=2", "'https://example.com/?$top=5&b=2'"),
    ("pwsh", "https://example.com/?$top=5&b=2", "'https://example.com/?$top=5&b=2'"),
    ("bash", "https://example.com/a%20b", "https://example.com/a%20b"),
    ("bash", "https://example.com/?x=$HOME", "'https://example.com/?x=$HOME'"),
    ("pwsh", "https://example.com/?x=$env:X", "'https://example.com/?x=$env:X'"),
    ("zsh", "https://example.com/?a=1", "'https://example.com/?a=1'"),
    # escapes typed by hand give way to the quotes
    ("bash", r"http://h/?a=1\&b=2", "'http://h/?a=1&b=2'"),
    ("cmd", "http://h/?a=1^&b=2", '"http://h/?a=1&b=2"'),
    # what a pasted address may hold stays text
    ("cmd", "https://h/a^ -o^ x", '"https://h/a^%20-o^%20x"'),
    ("nu", "https://h/^;ls", '"https://h/^;ls"'),
    ("bash", "https://example.com/`id`", "https://example.com/%60id%60"),
    ("bash", 'https://example.com/"$(id)"', "'https://example.com/%22$(id)%22'"),
    ("bash", r"https://example.com/?a\&b&id", "'https://example.com/?a&b&id'"),
    ("cmd", 'https://example.com/"&ver&"', '"https://example.com/%22&ver&%22"'),
    ("cmd", "https://example.com/a%20b%20c&d", '"https://example.com/a%20b%20c&d"'),
    *[(shell, r"https://example.com/\';id;'", "'https://example.com/%5C%27;id;%27'")
      for shell in ("bash", "zsh", "fish", "pwsh")],
    *[("pwsh", f"https://example.com/{q};Get-Date;{q}", f"'https://example.com/{code};Get-Date;{code}'")
      for q, code in (("'", "%27"), ('"', "%22"), ("\u2018", "%E2%80%98"), ("\u2019", "%E2%80%99"),
                      ("\u201b", "%E2%80%9B"))],
]


AS_TYPED = [
    ("bash", '"a b"'), ("bash", r"a\ b.txt"), ("bash", r"fichier\(1\).txt"),
    ("bash", "'un dossier'/*.log"), ("bash", "`pwd`/x"),
    ("pwsh", "'a b.txt'"), ("pwsh", "un` dossier"), ("pwsh", "(Get-Location)"), ("pwsh", "(Join-Path $PWD x)"),
    ("cmd", "a^&b.txt"),
    ("bash", r"file\[1\].txt"), ("bash", r"photo\#1.jpg"), ("bash", r"a\*b"), ("bash", "'a b.txt' 'c d.txt'"),
    ("bash", "'My Docs'*.log"), ("bash", "<(ls)"),
    ("pwsh", "(Get-Item x).FullName"), ("pwsh", "($f).FullName"), ("pwsh", "@('a.txt','b.txt')"),
    ("pwsh", r"$env:USERPROFILE\'My Docs'"), ("pwsh", "'a b','c d'"),
]


@pytest.mark.parametrize("shell, value, expected",
                         PLAIN + TRAILING_BACKSLASH + ADDRESS + [(s, v, v) for s, v in AS_TYPED])
def test_quoted_only_when_the_shell_needs_it(shell, value, expected):
    assert quoted(value, shell) == expected


@pytest.mark.parametrize("address", [
    "https://example.com/%HUB_TRIAL%", "https://example.com/%hub_trial:~0,1%", "https://example.com/%DATE%?a&b",
    "https://example.com/%20%CMDCMDLINE:~-1%", 'https://example.com/%HUB_TRIAL"', "https://example.com/%HUB_TRIAL'x",
])
def test_cmd_refuses_an_address_it_would_change(monkeypatch, address):
    monkeypatch.setenv("HUB_TRIAL", "secret")
    with pytest.raises(StoreError, match="cmd would replace"):
        quoted(address, "cmd")
    assert quoted(address, "bash")


@pytest.mark.skipif(sys.platform != "win32", reason="Windows PowerShell only")
def test_a_program_started_by_powershell_gets_one_address(tmp_path):
    """Quoted for PowerShell, passed on to a real program: one argument, nothing run, nothing replaced."""
    show = tmp_path / "show.py"
    show.write_text("import sys\nprint(len(sys.argv) - 1, sys.argv[1])\n", encoding="utf-8")
    script = tmp_path / "try.ps1"
    lines = [f"& '{sys.executable}' '{show}' " + quoted(f"https://example.com/{q} -o x;'RAN';{q}$HOME", "pwsh")
             for q in "'\"\u2018\u2019\u201b"]
    script.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")
    done = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
                          check=True, timeout=120, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    rows = done.stdout.splitlines()
    assert len(rows) == 5
    assert all(r.startswith("1 https://example.com/%") and r.endswith("$HOME") for r in rows)


def test_render_quotes_marked_parameters_only(hub_home):
    recipes = load()
    count = by_id(recipes, "count-lines")
    assert count.render("pwsh", {"file": "a b.txt"}) == '(Get-Content "a b.txt").Count'
    assert count.render("cmd", {"file": "a b.txt"}) == 'find /c /v "" "a b.txt"'
    # already between quotes in the spelling: left as it is
    for typed in ("a b", '"a b"'):
        assert by_id(recipes, "find-file").render("cmd", {"path": typed}) == 'dir /s /b "a b\\*.log"'
    # not marked: an alias takes several words
    assert by_id(recipes, "alias-create").render("pwsh") == "function gs { git status @args }"


def test_every_path_or_address_of_the_seeds_is_marked(hub_home):
    for recipe in load():
        for name, spec in recipe.params.items():
            assert bool(spec.get("quote")) == (name in ("path", "file", "other", "archive", "dest", "url")), (recipe.id, name)


def test_seeds_come_from_the_package(hub_home):
    assert list((hub_home / "recipes").iterdir()) == []
    assert {r.store for r in load()} == {"seeds"}


# A store as hub 0.3 left it: a seed as it was, one the person changed, one they had checked in another shell.
OLD = """- id: git-undo-last-commit
  intent: Annuler le dernier commit en gardant les changements
  tags: [git, annuler]
  variants: {any: git reset --soft HEAD~1}
  verified: [bash, pwsh, cmd, nu]
- id: git-branches-recent
  intent: Lister les branches, les plus récentes d'abord
  tags: [git, branches]
  variants: {any: git branch --sort=-committerdate -vv}
"""


def test_init_takes_out_the_copies_an_older_hub_made(hub_home, capsys):
    path = write(hub_home, "git", OLD)
    assert by_id(load(), "git-undo-last-commit").store == "personal"
    assert main(["check"]) == 0
    assert "1 recipes of your store are copies of seeds" in capsys.readouterr().out
    assert main(["init"]) == 0
    recipes = load()
    assert [r.id for r in recipes if r.store == "personal"] == ["git-branches-recent"]
    undo = by_id(recipes, "git-undo-last-commit")
    assert undo.store == "seeds" and undo.is_verified("nu")
    assert by_id(recipes, "git-branches-recent").render("bash").endswith("-vv")
    assert (path.parent / "git.yaml.bak").read_text(encoding="utf-8") == OLD
    before = sorted(p.name for p in path.parent.iterdir())
    assert main(["init"]) == 0
    assert sorted(p.name for p in path.parent.iterdir()) == before


def test_stores_win_in_order(hub_home, tmp_path, monkeypatch):
    elsewhere = tmp_path / "elsewhere"
    monkeypatch.setenv("HUB_TEAM_STORES", str(elsewhere))
    write(hub_home, "a", ONE.format("both", "mine"))
    write(hub_home, "a", ONE.format("both", "team") + ONE.format("which", "team"), "team/ours/recipes")
    write(hub_home, "ci", "on: push\n", "team/ours/.github")
    write(elsewhere, "b", ONE.format("which", "far") + ONE.format("far", "far"), ".")
    recipes = load()
    assert by_id(recipes, "both").intent == "mine" and by_id(recipes, "both").hides == ["team:ours"]
    assert by_id(recipes, "which").store == "team:ours"
    assert by_id(recipes, "which").hides == ["team:elsewhere", "seeds"]
    assert by_id(recipes, "far").store == "team:elsewhere"
    assert problems(recipes) == []


def test_an_id_twice_in_one_store_is_still_a_problem(hub_home):
    write(hub_home, "a", ONE.format("twice", "x") * 2)
    assert "id already used" in "\n".join(problems(load()))


def test_a_broken_team_file_stops_nothing_but_is_told(hub_home, capsys):
    write(hub_home, "bad", "- [", "team/ours")
    assert len(load()) >= 60
    assert "bad.yaml" in capsys.readouterr().err
    assert main(["check"]) == 1
    assert "bad.yaml" in capsys.readouterr().out


@pytest.mark.parametrize("content, message", [
    ("- intent: été\n".encode("utf-16"), "save it again as UTF-8"),
    ("- intent: été\n".encode("latin-1"), "save it again as UTF-8"),
    (b"format: 99\nrecipes: []\n", "written by a newer hub"),
    (b"format: two\nrecipes: []\n", "format must be a whole number"),
    (b"recipes: []\n", "must hold a list"),
])
def test_a_file_that_cannot_be_read_is_named(hub_home, capsys, content, message):
    (hub_home / "recipes" / "local.yaml").write_bytes(content)
    for command in (["check"], ["find", "port"]):
        assert main(command) == 2
        err = capsys.readouterr().err
        assert "local.yaml" in err and message in err


def test_a_file_with_the_mark_windows_editors_put_is_read(hub_home):
    (hub_home / "recipes" / "local.yaml").write_bytes(ONE.format("mine", "été").encode("utf-8-sig"))
    assert by_id(load(), "mine").intent == "été"


def test_an_old_file_is_read_and_written_in_the_current_format(hub_home):
    path = write(hub_home, "local", ONE.format("mine", "x"))
    assert main(["verify", "mine", "--shell", "bash"]) == 0
    assert path.read_text(encoding="utf-8").startswith(f"format: {PLAIN_FORMAT}\nrecipes:\n")
    assert by_id(load(), "mine").verified == ["bash"]


def test_every_field_survives_a_round_trip(tmp_path):
    full = Recipe(id="r", intent="i", variants={"bash": "x {{p}}", "bash@macos": ""}, aliases=["a"], tags=["t"],
                  see_also=["s"], needs={"": ["x"], "bash": ["y"]}, params={"p": {"choices": ["1"]}},
                  verified=["bash"], danger=True, notes="n")
    save_file(tmp_path / "f.yaml", [full])
    assert load_file(tmp_path / "f.yaml")[0].to_dict() == full.to_dict()
    simple = Recipe(id="r", intent="i", variants={"any": "x"}, needs={"": ["x"]})
    assert simple.to_dict()["needs"] == ["x"]


def test_a_mark_on_a_seed_makes_no_copy_and_falls_with_the_spelling(hub_home):
    assert main(["verify", "ssh-key-create", "--shell", "bash"]) == 0
    recipe = by_id(load(), "ssh-key-create")
    assert recipe.store == "seeds" and recipe.is_verified("bash")
    marks = hub_home / "marks.yaml"
    marks.write_text(marks.read_text(encoding="utf-8").replace("ssh-keygen", "ssh-other"), encoding="utf-8")
    assert not by_id(load(), "ssh-key-create").is_verified("bash")
    assert main(["verify", "list-hidden", "--shell", "bash", "--undo"]) == 0
    assert not by_id(load(), "list-hidden").is_verified("bash")


def test_a_seed_that_is_changed_becomes_a_personal_copy(hub_home):
    seed = by_id(load(), "tail-follow")
    before = seed.source.read_bytes()
    content = load_file(seed.source)
    by_id(content, "tail-follow").variants["cmd"] = "type {{file}} & rem {{lines}}"
    save_file(seed.source, content)
    assert seed.source.read_bytes() == before
    assert [r.id for r in load() if r.store == "personal"] == ["tail-follow"]


def test_spellings_by_system():
    r = Recipe(id="r", intent="i", variants={"bash": "gnu", "bash@macos": "bsd", "bash@windows": "", "zsh": "z"},
               verified=["bash"])
    assert problems([r]) == []
    assert r.variant_for("bash", "linux") == ("bash", "gnu")
    assert r.variant_for("fish", "macos") == ("bash@macos", "bsd")
    assert r.variant_for("zsh", "macos") == ("zsh", "z")
    assert r.variant_for("bash", "windows") is None
    assert r.is_verified("bash", "linux") and not r.is_verified("bash", "macos")
    assert r.mark_for("bash", "macos") == "bash@macos"
    wrong = Recipe(id="r", intent="i", variants={"bash@bsd": "x"})
    assert "unknown system" in problems([wrong])[0]


def test_a_recipe_whose_program_is_missing_is_left_out(hub_home, capsys):
    write(hub_home, "local", """- {id: zz-one, intent: zzz un, needs: [no-such-tool], variants: {any: a}}
- {id: zz-two, intent: zzz deux, needs: {pwsh: no-such-tool}, variants: {bash: a, pwsh: b}}
""")
    shown, lacking = usable([r for r in load() if r.store == "personal"], "bash")
    assert [r.id for r in shown] == ["zz-two"] and [r.id for r in lacking] == ["zz-one"]
    assert main(["find", "zzz", "--shell", "bash"]) == 0
    seen = capsys.readouterr()
    assert "zz-one" not in seen.out and "no-such-tool" in seen.err
    assert main(["find", "zzz", "--all"]) == 0
    assert "zz-one" in capsys.readouterr().out


def test_aliases_and_related_recipes(hub_home, capsys):
    write(hub_home, "local", "- {id: mine, intent: i, aliases: [other-name], see_also: [kill-pid], variants: {any: x}}\n")
    assert lookup(load(), "other-name").id == "mine"
    assert main(["show", "other-name"]) == 0
    out = capsys.readouterr().out
    assert "also called: other-name" in out and "Tuer un processus" in out
    write(hub_home, "local", "- {id: mine, intent: i, aliases: [kill-pid], see_also: [nothing], variants: {any: x}}\n")
    assert main(["check"]) == 1
    out = capsys.readouterr().out
    assert "alias kill-pid is the id of a recipe" in out and "see_also names nothing" in out


def test_a_control_character_is_reported():
    assert "control character" in problems([Recipe(id="r", intent="i", variants={"any": "echo a\x1b[2K"})])[0]


def test_a_search_that_finds_nothing_is_remembered(hub_home, monkeypatch):
    seen = []
    monkeypatch.setattr("shell_hub.usage.record_empty", lambda query, shell: seen.append((query, shell)))
    write(hub_home, "local", "- {id: zz-one, intent: zzz, needs: [no-such-tool], variants: {any: a}}\n")
    assert main(["find", "qqqxxx", "www", "--shell", "bash"]) == 1
    assert main(["find", "zzz", "--shell", "bash"]) == 1  # the recipe exists: a program is missing
    assert main(["find", "port", "--shell", "bash"]) == 0
    assert seen == [("qqqxxx www", "bash")]
