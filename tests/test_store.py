import subprocess
import sys

import pytest
from helpers import by_id

from shell_hub.cli import main
from shell_hub.store import Recipe, StoreError, load, problems, quoted


def test_seeds_are_valid(hub_home):
    recipes = load()
    assert len(recipes) >= 30
    assert problems(recipes) == []


def test_init_never_overwrites(hub_home, capsys):
    path = hub_home / "recipes" / "git.yaml"
    path.write_text("[]\n", encoding="utf-8")
    assert main(["init"]) == 0
    assert path.read_text(encoding="utf-8") == "[]\n"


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


def test_init_refresh_rewrites_seeds_only(hub_home):
    seed = hub_home / "recipes" / "git.yaml"
    mine = hub_home / "recipes" / "local.yaml"
    seed.write_text("[]\n", encoding="utf-8")
    mine.write_text("[]\n", encoding="utf-8")
    assert main(["init", "--refresh"]) == 0
    assert "git-log-graph" in seed.read_text(encoding="utf-8")
    assert mine.read_text(encoding="utf-8") == "[]\n"


def test_seeds_verified_marks_match_the_smoke_run(hub_home):
    recipes = load()
    assert by_id(recipes, "list-hidden").verified == ["bash", "pwsh", "cmd"]
    assert by_id(recipes, "kill-pid").verified == []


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
            assert bool(spec.get("quote")) == (name in ("path", "file", "archive", "dest", "url")), (recipe.id, name)


def test_refresh_keeps_a_copy_of_an_edited_seed_file(hub_home, capsys):
    recipes = hub_home / "recipes"
    seed = recipes / "git.yaml"
    original = seed.read_text(encoding="utf-8")
    for edited in ("# one\n", "# two\n"):
        seed.write_text(edited, encoding="utf-8")
        assert main(["init", "--refresh"]) == 0
        assert seed.read_text(encoding="utf-8") == original
    assert (recipes / "git.yaml.bak").read_text(encoding="utf-8") == "# one\n"
    assert (recipes / "git.yaml.bak2").read_text(encoding="utf-8") == "# two\n"
    assert len(list(recipes.glob("*.bak*"))) == 2  # an untouched seed file leaves no copy
    assert problems(load()) == []


def test_refresh_replaces_a_file_in_another_encoding(hub_home):
    recipes = hub_home / "recipes"
    (recipes / "git.yaml").write_bytes("- intent: été\n".encode("latin-1"))
    assert main(["init", "--refresh"]) == 0
    assert (recipes / "git.yaml.bak").read_bytes() == "- intent: été\n".encode("latin-1")
    assert problems(load()) == []
