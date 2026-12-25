import io

import pytest

from shell_hub import history, usage
from shell_hub.cli import main
from shell_hub.search import rank, score
from shell_hub.secrets import looks_secret
from shell_hub.store import Recipe, StoreError, load, problems


def by_id(recipes, recipe_id):
    return next(r for r in recipes if r.id == recipe_id)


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


def test_search_ignores_accents_and_needs_every_word(hub_home):
    recipes = load()
    assert rank("ecoute port", recipes, "pwsh")[0].id == "port-listen"
    assert rank("reseau", recipes, "bash")
    assert rank("port licorne", recipes, "bash") == []
    assert score("Get-NetTCP", by_id(recipes, "port-listen"), "bash") == 0
    assert score("Get-NetTCP", by_id(recipes, "port-listen"), "pwsh") > 0


def test_rank_prefers_the_most_used_on_ties():
    a = Recipe(id="a", intent="same words", variants={"any": "x"})
    b = Recipe(id="b", intent="same words", variants={"any": "y"})
    assert [r.id for r in rank("same", [a, b], "bash", {"b": 3})] == ["b", "a"]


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


@pytest.mark.parametrize("line", [
    "export GITHUB_TOKEN=ghp_abcdefghijklmnopqrstuvwxyz0123456789",
    '$env:API_KEY = "abcd1234efgh"',
    "curl -H 'Authorization: Bearer abcdefghijklmnopqrstuvwxyz' https://example.com",
    "git clone https://alice:hunter2pass@example.com/repo.git",
    "mysql --password=hunter2 -u root",
])
def test_secrets_are_seen(line):
    assert looks_secret(line)


@pytest.mark.parametrize("line", [
    "git status",
    'export {{name}}="{{value}}"',
    "kubectl get pods -A",
    "echo %PATH:;=&echo.%",
    "git log --oneline --graph --decorate -n 30",
])
def test_plain_commands_are_not_secrets(line):
    assert not looks_secret(line)


def test_pick_prints_only_the_command(hub_home, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("1\n3000\n"))
    assert main(["pick", "--shell", "cmd", "--query=port ecoute"]) == 0
    out = capsys.readouterr()
    assert out.out == "netstat -ano | findstr LISTENING | findstr :3000\n"
    assert "not yet verified in cmd" in out.err
    assert usage.counts() == {"port-listen": 1}


def test_pick_cancel_and_no_match(hub_home, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("\n"))
    assert main(["pick", "--shell", "bash", "--query=git"]) == 1
    assert main(["pick", "--shell", "bash", "--query=licorne"]) == 1
    assert capsys.readouterr().out == ""
    assert usage.counts() == {}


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


def test_history_drops_secrets_and_counts(tmp_path):
    path = tmp_path / "history.txt"
    path.write_text(
        "git status\n" * 3 + "docker compose up -d\n" * 2 + "export TOKEN=abcdef1234567890\n" * 5
        + ": 1700000000:0;kubectl get pods -A\n" * 2 + "ls\n" * 9 + "only once here\n",
        encoding="utf-8",
    )
    top, read, dropped = history.top_commands(path)
    assert top == [(3, "git status"), (2, "docker compose up -d"), (2, "kubectl get pods -A")]
    assert dropped == 5 and read == 22


def test_shell_init_scripts(hub_home, capsys):
    for shell, marker in (("pwsh", "Set-PSReadLineKeyHandler"), ("bash", "bind -x"), ("zsh", "bindkey")):
        assert main(["shell-init", shell]) == 0
        assert marker in capsys.readouterr().out
