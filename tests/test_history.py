import io
import shlex
import sqlite3
import time

from helpers import by_id

from shell_hub import history
from shell_hub.cli import main
from shell_hub.store import load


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


def _texts(path, shell=None):
    return [(e.text, e.at) for e in history.read_entries(path, shell)]


def _write(tmp_path, name, content):
    path = tmp_path / name
    path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
    return path


def test_reads_bash_dates(tmp_path):
    path = _write(tmp_path, ".bash_history", "make old\n#1700000000\nmake a\n# a comment\n#1700000100\nmake b\n")
    assert _texts(path) == [("make old", None), ("make a", 1700000000), ("make b", 1700000100)]


def test_reads_zsh_dates_long_commands_and_accents(tmp_path):
    # zsh writes the byte 0x83 before some bytes, here the second one of the letter à.
    path = _write(tmp_path, ".zsh_history",
                  b": 1700000000:3;docker run \\\\\n  -it demo\n: 1700000009:0;echo voil\xc3\x83\x80\n")
    assert _texts(path) == [("docker run \\\n  -it demo", 1700000000), ("echo voilà", 1700000009)]


def test_reads_powershell_long_commands(tmp_path):
    path = _write(tmp_path, "ConsoleHost_history.txt", "docker run ``\r\n  -it demo\r\ngit status\r\n")
    assert _texts(path) == [("docker run `\n  -it demo", None), ("git status", None)]


def test_reads_fish(tmp_path):
    path = _write(tmp_path, "fish_history",
                  "- cmd: echo a\\\\tb\\necho c\n  when: 1700000000\n  paths:\n    - x\n- cmd: git log\n  when: 1700000005\n")
    assert _texts(path) == [("echo a\\tb\necho c", 1700000000), ("git log", 1700000005)]
    assert history.shell_of(path) == "fish"


def test_reads_nushell_text_and_sqlite(tmp_path):
    path = _write(tmp_path, "history.txt", "ls | where size > 1kb\ndef f [] {<\\n>  ls<\\n>}\n")
    assert _texts(path, "nu")[1] == ("def f [] {\n  ls\n}", None)
    base = tmp_path / "history.sqlite3"
    db = sqlite3.connect(base)
    db.execute("create table history (id integer primary key, command_line text not null, start_timestamp integer)")
    db.execute("insert into history values (1, 'git status', 1700000000123), (2, 'git log', null)")
    db.commit()
    db.close()
    assert _texts(base) == [("git status", 1700000000), ("git log", None)]
    assert history.shell_of(base) == "nu"


def test_a_database_of_something_else_is_an_error_not_a_crash(hub_home, tmp_path, capsys):
    base = tmp_path / "other.sqlite3"
    db = sqlite3.connect(base)
    db.execute("create table t (a)")
    db.commit()
    db.close()
    assert main(["history", "--file", str(base)]) == 2
    assert "not a Nushell history" in capsys.readouterr().err


def test_reads_clink(tmp_path):
    path = _write(tmp_path, "clink_history", "|CTAG_1_2_3_4\n|\ttime=1700000000\ndir /s build\n|eleted line\nipconfig /all\n")
    assert _texts(path) == [("dir /s build", 1700000000), ("ipconfig /all", None)]


def test_finds_the_file_of_each_shell(tmp_path, monkeypatch):
    monkeypatch.setattr(history.Path, "home", lambda: tmp_path)
    for name in ("XDG_DATA_HOME", "APPDATA", "LOCALAPPDATA"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("CLINK_PROFILE", str(tmp_path / "clink"))
    expected = {"fish": ".local/share/fish/fish_history", "nu": "config/nushell/history.sqlite3",
                "cmd": "clink/clink_history"}
    for shell, relative in expected.items():
        assert history.history_file(shell) is None
        path = tmp_path / relative
        path.parent.mkdir(parents=True)
        path.write_text("x", encoding="utf-8")
        assert history.history_file(shell) == path


def _dated(tmp_path):
    now = int(time.time())
    lines = []
    for days, command, times in ((200, "make old-target", 20), (3, "make new-target", 4)):
        lines += [f": {now - days * history.DAY}:0;{command}"] * times
    return _write(tmp_path, ".zsh_history", "\n".join(lines) + "\n")


def test_dates_give_the_age(hub_home, tmp_path, capsys):
    path = _dated(tmp_path)
    assert main(["history", "--file", str(path)]) == 0
    out = capsys.readouterr().out
    assert out.index("make new-target") < out.index("make old-target")
    assert "last used 3 days ago" in out and "last used 200 days ago" in out
    assert main(["history", "--file", str(path), "--since", "30"]) == 0
    assert "old-target" not in capsys.readouterr().out


def test_since_needs_dates(hub_home, tmp_path, capsys):
    path = _write(tmp_path, "h.txt", "git status\n" * 3)
    assert main(["history", "--file", str(path), "--since", "30"]) == 2
    assert "has no dates" in capsys.readouterr().err


def _answers(monkeypatch, *lines):
    monkeypatch.setattr("sys.stdin", io.StringIO("".join(line + "\n" for line in lines)))


def test_add_makes_a_recipe_of_a_line(hub_home, tmp_path, monkeypatch, capsys):
    path = _write(tmp_path, ".bash_history", "ssh deploy@web.example.org -p 2222\n" * 3 + "git status\n" * 5)
    # the only match, host renamed, port left as text, an intent, the id proposed, not dangerous, recorded
    _answers(monkeypatch, "1", "server", "-", "Ouvrir le serveur", "", "", "y")
    assert main(["history", "--file", str(path), "--add", "SSH"]) == 0
    recipe = by_id(load(), "ouvrir-le-serveur")
    assert recipe.variants == {"bash": "ssh {{server}} -p 2222"}
    assert recipe.params == {"server": {"default": "deploy@web.example.org"}}
    assert recipe.verified == [] and not recipe.danger
    assert main(["check"]) == 0
    capsys.readouterr()
    main(["history", "--file", str(path)])
    assert "3 = ssh deploy@web.example.org -p 2222" in capsys.readouterr().out
    assert main(["history", "--file", str(path), "--add", "ssh"]) == 1  # already a recipe


def test_add_records_nothing_without_a_yes(hub_home, tmp_path, monkeypatch):
    path = _write(tmp_path, ".bash_history", "rm -r ./build\n" * 3)
    before = len(load())
    for answers in ((), ("",), ("9",), ("1",), ("1", "", ""), ("1", "", "Effacer", "", "", ""),
                    ("1", "", "Effacer", "", "")):
        _answers(monkeypatch, *answers)
        assert main(["history", "--file", str(path), "--add"]) == 1
    assert len(load()) == before
    _answers(monkeypatch, "1", "", "Effacer", "", "", "y")
    assert main(["history", "--file", str(path), "--add"]) == 0
    assert by_id(load(), "effacer").danger


def test_zoxide_lines(hub_home, tmp_path, capsys):
    folder = tmp_path / "l'atelier"
    folder.mkdir()
    path = _write(tmp_path, ".bash_history", f'cd "{folder}"\n' * 4 + "cd ..\n" * 9 + f"cd {tmp_path / 'gone'}\n")
    assert main(["history", "--file", str(path), "--zoxide", "--shell", "bash"]) == 0
    out = capsys.readouterr()
    assert out.out == f"zoxide add --score 4 -- {shlex.quote(str(folder))}\n"
    assert "1 folders, 2 left out" in out.err
