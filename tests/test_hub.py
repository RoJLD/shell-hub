import io
import subprocess
from pathlib import Path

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


# --- values with spaces, quotes and accents ----------------------------------

from shell_hub.store import quoted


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


def test_pick_reads_its_query_from_the_environment(hub_home, monkeypatch, capsys):
    monkeypatch.setenv("HUB_QUERY", 'git log -S "deux mots"')
    monkeypatch.setattr("sys.stdin", io.StringIO("\n"))
    assert main(["pick", "--shell", "pwsh"]) == 1
    assert '« git log -S "deux mots" »' in capsys.readouterr().err
    monkeypatch.setattr("sys.stdin", io.StringIO("1\n\n"))
    assert main(["pick", "--shell", "pwsh", "--query=port"]) == 0
    assert "Get-NetTCPConnection" in capsys.readouterr().out


def test_pick_shows_the_note_of_an_unverified_recipe(hub_home, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("1\n\n"))
    assert main(["pick", "--shell", "bash", "--query=port"]) == 0
    assert "Git Bash n'a pas ss" in capsys.readouterr().err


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


@pytest.mark.skipif(sys.platform != "win32", reason="Windows PowerShell only")
@pytest.mark.parametrize("line", ['git log -S "deux mots"', 'cd "C:\\Program Files\\"', "qui écoute"])
def test_powershell_binding_keeps_quotes_and_accents(tmp_path, line):
    """The binding itself, in Windows PowerShell on code page 850, with a stand-in for the editor and for hub."""
    fake = tmp_path / "fake_hub.py"
    fake.write_text("import os, sys\nsys.stdout.reconfigure(encoding='utf-8')\nprint('[' + os.environ['HUB_QUERY'] + ']')\n",
                    encoding="utf-8")
    (tmp_path / "hub.cmd").write_text(f'@"{sys.executable}" "{fake}" %*\n', encoding="utf-8")
    source = (Path(translate.__file__).parent / "shell" / "hub.ps1").read_text(encoding="utf-8")
    source = source.replace("[Microsoft.PowerShell.PSConsoleReadLine]", "[FakeEditor]")
    source = source[:source.index("Set-PSReadLineKeyHandler")]
    script = tmp_path / "try.ps1"
    out = tmp_path / "out.txt"
    script.write_text(
        "Add-Type 'public class FakeEditor { public static string Line; public static string Got;"
        " public static void GetBufferState(ref string l, ref int c) { l = Line; }"
        " public static void RevertLine() {} public static void InvokePrompt() { Got = \"none\"; }"
        " public static void Insert(string s) { Got = s; } }'\n"
        + source.replace("$cursor = $null", "$cursor = 0")
        + f"\n$env:PATH = '{tmp_path};' + $env:PATH\n"
        "[Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding(850)\n"
        f"[FakeEditor]::Line = '{line}'\nInvoke-HubPick\n"
        f"[IO.File]::WriteAllText('{out}', [FakeEditor]::Got + '|' + [Console]::OutputEncoding.CodePage"
        " + '|' + $env:HUB_QUERY)\n", encoding="utf-8-sig")
    done = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
                          capture_output=True, timeout=120, stdin=subprocess.DEVNULL)
    assert out.is_file(), done.stderr.decode("cp850", "replace")
    assert out.read_text(encoding="utf-8") == f"[{line}]|850|"


def _history_file(tmp_path):
    old = ["deploy --env staging --tag old"] * 30
    filler = [f"echo filler line {i}" for i in range(600)]
    recent = ["kubectl get pods -n web"] * 6
    lines = (
        old + filler
        + ["cd 'c:\\work\\alpha'"] * 40 + ["cd 'C:\\work\\alpha\\'"] * 5 + ["Set-Location C:\\work\\beta"] * 3
        + ["$global:LASTEXITCODE = 0"] * 12 + ["& c:/work/alpha/.venv/Scripts/Activate.ps1"] * 9
        + ["[Console]::OutputEncoding = [Text.Encoding]::UTF8"] * 4
        + ["export API_TOKEN=abcdef0123456789abcdef"] + recent
    )
    path = tmp_path / "history.txt"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_history_sorts_places_and_tool_lines_apart(tmp_path):
    found = history.sort_history(_history_file(tmp_path))
    texts = {c.text for c in found.commands}
    assert "kubectl get pods -n web" in texts
    assert not any(t.startswith(("cd ", "Set-Location", "$global", "&", "[Console]")) for t in texts)
    places = {p.text.lower(): p.count for p in found.places}
    assert places == {"c:\\work\\alpha": 45, "c:\\work\\beta": 3}
    assert sum(t.count for t in found.tools) == 25
    assert found.dropped == 1


def test_history_score_puts_what_is_still_used_first(tmp_path):
    found = history.sort_history(_history_file(tmp_path))
    by_score = [c.text for c in history.ordered(found.commands, "score")]
    by_count = [c.text for c in history.ordered(found.commands, "count")]
    assert by_count[0] == "deploy --env staging --tag old"
    assert by_score[0] == "kubectl get pods -n web"
    assert history.ordered(found.commands, "recent")[0].text == "kubectl get pods -n web"


def test_history_recent_reads_only_the_end(tmp_path):
    found = history.sort_history(_history_file(tmp_path), recent=10)
    assert found.read == 10
    assert [c.text for c in found.commands] == ["kubectl get pods -n web"]


def test_history_command_prints_three_parts(hub_home, tmp_path, capsys):
    assert main(["history", "--file", str(_history_file(tmp_path))]) == 0
    out = capsys.readouterr()
    assert "Commands, sorted by score" in out.out
    assert "Places: 48 moves to 2 folders" in out.out
    assert "Left out: 25 lines" in out.out
    assert "API_TOKEN" not in out.out + out.err
    assert "nothing was written" in out.err
