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
    assert "nobody has checked this one in cmd yet" in out.err
    assert "[" in out.err and "]" in out.err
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


# --- translate ---------------------------------------------------------------

import sys
import types

from shell_hub import translate


def fake_translator(tmp_path, answer):
    script = tmp_path / "fake_model.py"
    script.write_text(
        "import sys\nprompt = sys.stdin.read()\nassert 'Translate a shell command' in prompt\n"
        f"sys.stdout.write({answer!r})\n", encoding="utf-8")
    return f'"{sys.executable}" "{script}"'


def test_exact_word_ranks_first(hub_home):
    assert rank("port", load(), "pwsh")[0].id == "port-listen"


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


def test_doctor_reports_without_changing(hub_home, capsys, monkeypatch):
    monkeypatch.setenv("HUB_TRANSLATOR", "ollama run some-model")
    assert main(["doctor", "--shell", "cmd"]) == 0
    out = capsys.readouterr().out
    assert "37 recipes" in out and "for cmd" in out and "ollama run some-model" in out
    assert "stdin and stderr are used" in out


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
