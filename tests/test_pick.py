import io
import subprocess
import sys
from pathlib import Path

import pytest

from shell_hub import translate, usage
from shell_hub.cli import main

PROBES = """\
- id: probe-port
  intent: Sonde zzprobe pour un port
  aliases: [zzalias]
  notes: Note de la sonde.
  params:
    port: {default: 8080}
  variants:
    cmd: echo port {{port}}
    bash: echo port {{port}}
- id: probe-checked
  intent: Sonde zzchecked
  verified: [bash]
  variants:
    bash: echo checked
- id: probe-level
  intent: Sonde zzlevel avec choix
  params:
    level: {choices: [debug, info, error], default: info}
    branch: {choices_from: "%s"}
  variants:
    bash: echo {{level}} {{branch}}
- id: probe-tool
  intent: Sonde zztool sans son outil
  needs: [zz-no-such-program]
  variants:
    bash: zz-no-such-program --run
"""


@pytest.fixture
def probes(hub_home, tmp_path):
    """Recipes of the tests' own, so that nothing here depends on what the seeds say."""
    lines = tmp_path / "lines.py"
    lines.write_text("print('main')\nprint('dev')\n", encoding="utf-8")
    command = f'"{Path(sys.executable).as_posix()}" "{lines.as_posix()}"'
    (hub_home / "recipes" / "probes.yaml").write_text(PROBES % command.replace('"', '\\"'), encoding="utf-8")
    return hub_home


def test_pick_prints_only_the_command(probes, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("1\n3000\n"))
    assert main(["pick", "--shell", "cmd", "--query=zzprobe"]) == 0
    out = capsys.readouterr()
    assert out.out == "echo port 3000\n"
    assert "nobody has checked this one in cmd yet" in out.err
    assert "Note de la sonde." in out.err
    assert "[probe-port]" in out.err
    assert usage.counts() == {"probe-port": 1}


def test_pick_keeps_the_default_and_says_nothing_of_a_checked_recipe(probes, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("1\n\n"))
    assert main(["pick", "--shell", "bash", "--query=zzprobe"]) == 0
    assert capsys.readouterr().out == "echo port 8080\n"
    monkeypatch.setattr("sys.stdin", io.StringIO("1\n"))
    assert main(["pick", "--shell", "bash", "--query=zzchecked"]) == 0
    out = capsys.readouterr()
    assert out.out == "echo checked\n" and "nobody has checked" not in out.err and "✓" in out.err


def test_pick_finds_a_recipe_by_its_alias(probes, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("1\n\n"))
    assert main(["pick", "--shell", "bash", "--query=zzalias"]) == 0
    assert capsys.readouterr().out == "echo port 8080\n"


def test_pick_cancel_and_no_match(probes, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("\n"))
    assert main(["pick", "--shell", "bash", "--query=zzprobe"]) == 1
    assert main(["pick", "--shell", "bash", "--query=licorne"]) == 1
    assert capsys.readouterr().out == ""
    assert usage.counts() == {}


def test_pick_names_the_program_that_is_missing(probes, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("1\n"))
    assert main(["pick", "--shell", "bash", "--query=zztool"]) == 1
    err = capsys.readouterr().err
    assert "nothing matches" in err and "probe-tool would match, but zz-no-such-program is not installed" in err


def test_pick_offers_choices_by_number_or_value(probes, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("1\n3\n2\n"))
    assert main(["pick", "--shell", "bash", "--query=zzlevel"]) == 0
    out = capsys.readouterr()
    assert out.out == "echo error dev\n"
    assert "  1  debug" in out.err and "  2  dev" in out.err
    monkeypatch.setattr("sys.stdin", io.StringIO("1\n\nfeature/x\n"))
    assert main(["pick", "--shell", "bash", "--query=zzlevel"]) == 0
    assert capsys.readouterr().out == "echo error feature/x\n"  # Enter repeats the level given last


def test_pick_asks_again_for_a_value_outside_a_closed_list(probes, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("1\nloud\ndebug\nmain\n"))
    assert main(["pick", "--shell", "bash", "--query=zzlevel"]) == 0
    out = capsys.readouterr()
    assert out.out == "echo debug main\n" and "level takes one of: debug, info, error" in out.err


def test_shell_init_scripts(hub_home, capsys):
    for shell, marker in (("pwsh", "Set-PSReadLineKeyHandler"), ("bash", "bind -x"), ("zsh", "bindkey")):
        assert main(["shell-init", shell]) == 0
        assert marker in capsys.readouterr().out


def test_pick_reads_its_query_from_the_environment(probes, monkeypatch, capsys):
    monkeypatch.setenv("HUB_QUERY", 'git log -S "deux mots"')
    monkeypatch.setattr("sys.stdin", io.StringIO("\n"))
    assert main(["pick", "--shell", "pwsh"]) == 1
    assert '« git log -S "deux mots" »' in capsys.readouterr().err
    monkeypatch.setenv("HUB_QUERY", "zzprobe")
    monkeypatch.setattr("sys.stdin", io.StringIO("1\n\n"))
    assert main(["pick", "--shell", "bash"]) == 0
    assert capsys.readouterr().out == "echo port 8080\n"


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


def test_a_search_with_no_recipe_is_remembered(probes, monkeypatch, capsys):
    seen = []
    monkeypatch.setattr(usage, "record_empty", lambda query, shell: seen.append((query, shell)))
    monkeypatch.setattr("sys.stdin", io.StringIO("\n"))
    assert main(["pick", "--shell", "bash", "--query=licorne rose"]) == 1
    assert seen == [("licorne rose", "bash")]
    assert main(["pick", "--shell", "bash", "--query=zzprobe"]) == 1  # cancelled, but a recipe matched
    assert main(["pick", "--shell", "bash", "--query=zztool"]) == 1  # the recipe exists, its program is missing
    assert main(["pick", "--shell", "bash", "--query="]) == 1
    assert seen == [("licorne rose", "bash")]


def test_the_search_typed_in_a_picker_is_remembered_when_it_closes(probes, monkeypatch):
    from shell_hub import picker
    from shell_hub.commands import pick

    seen = []
    monkeypatch.setattr(usage, "record_empty", lambda query, shell: seen.append(query))
    monkeypatch.setattr(pick, "_ways", lambda: ["builtin", "list"])

    def typed_then_cancelled(state):
        for char in "licorne":
            state.key(char)
        return None

    monkeypatch.setattr(picker, "run", typed_then_cancelled)
    assert main(["pick", "--shell", "bash", "--query="]) == 1
    assert seen == ["licorne"]

    monkeypatch.setattr(pick, "_ways", lambda: ["fzf"])
    monkeypatch.setattr(pick, "_choose_fzf", lambda ranked, shell, query, *_: (None, "dragon vert"))
    assert main(["pick", "--shell", "bash", "--query="]) == 1
    monkeypatch.setattr(pick, "_choose_fzf", lambda ranked, shell, query, *_: (None, "zzprobe"))
    assert main(["pick", "--shell", "bash", "--query="]) == 1
    assert seen == ["licorne", "dragon vert"]


def test_fzf_gives_back_what_was_typed(probes, monkeypatch):
    from shell_hub.commands import pick
    from shell_hub.store import load

    recipes = [r for r in load() if r.id.startswith("probe-")]

    class Done:
        def __init__(self, code, out):
            self.returncode, self.stdout = code, out

    monkeypatch.setattr(pick.subprocess, "run", lambda argv, **kw: Done(1, "licorne\n") if "--print-query" in argv else None)
    assert pick._choose_fzf(recipes, "bash", "") == (None, "licorne")
    monkeypatch.setattr(pick.subprocess, "run", lambda argv, **kw: Done(0, "zz\nprobe-port\tSonde\techo\n"))
    chosen, typed = pick._choose_fzf(recipes, "bash", "")
    assert chosen.id == "probe-port" and typed == "zz"


def test_the_last_value_is_offered_and_enter_repeats_it(probes, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("1\n3000\n"))
    assert main(["pick", "--shell", "bash", "--query=zzprobe"]) == 0
    assert capsys.readouterr().out == "echo port 3000\n"
    monkeypatch.setattr("sys.stdin", io.StringIO("1\n\n"))
    assert main(["pick", "--shell", "bash", "--query=zzprobe"]) == 0
    out = capsys.readouterr()
    assert out.out == "echo port 3000\n" and "port [3000]" in out.err
    monkeypatch.setattr("sys.stdin", io.StringIO("1\n9090\n"))
    assert main(["pick", "--shell", "bash", "--query=zzprobe"]) == 0
    assert capsys.readouterr().out == "echo port 9090\n"


def test_a_value_that_looks_secret_is_not_kept(probes):
    from shell_hub import lastvalues

    lastvalues.remember("probe-port", {"port": "8081", "password": "hunter2hunter2", "url": "https://u:pw12345678@host/x"})
    assert lastvalues.last("probe-port") == {"port": "8081"}
    assert not (probes / "recipes" / "values.json").exists() and (probes / "values.json").is_file()
    (probes / "values.json").write_text("not json", encoding="utf-8")
    assert lastvalues.last("probe-port") == {}


def test_a_last_value_outside_a_closed_list_is_forgotten(probes, monkeypatch, capsys):
    from shell_hub import lastvalues

    lastvalues.remember("probe-level", {"level": "loud", "branch": "dev"})
    monkeypatch.setattr("sys.stdin", io.StringIO("1\n\n\n"))
    assert main(["pick", "--shell", "bash", "--query=zzlevel"]) == 0
    assert capsys.readouterr().out == "echo info dev\n"


def test_copy_sends_the_command_to_the_clipboard_and_leaves_the_line(probes, monkeypatch, capsys):
    from shell_hub import clipboard

    taken = []
    monkeypatch.setattr(clipboard, "copy", lambda text: taken.append(text) or True)
    monkeypatch.setattr("sys.stdin", io.StringIO("1\n\n"))
    assert main(["pick", "--shell", "bash", "--query=zzprobe", "--copy"]) == 0
    out = capsys.readouterr()
    assert taken == ["echo port 8080"] and out.out == "" and "echo port 8080" in out.err
    monkeypatch.setattr(clipboard, "copy", lambda text: False)
    monkeypatch.setattr("sys.stdin", io.StringIO("1\n\n"))
    assert main(["pick", "--shell", "bash", "--query=zzprobe", "--copy"]) == 0
    assert capsys.readouterr().out == "echo port 8080\n"


def test_clipboard_programs_by_system(monkeypatch):
    from shell_hub import clipboard

    assert clipboard.programs("win32")[0] == (["clip.exe"], "utf-16")
    assert clipboard.programs("darwin") == [(["pbcopy"], "utf-8")]
    assert clipboard.programs("linux")[-1][0] == ["clip.exe"]  # WSL
    ran = []

    class Done:
        returncode = 0

    monkeypatch.setattr(clipboard.shutil, "which", lambda name: name if name == "xclip" else None)
    monkeypatch.setattr(clipboard.subprocess, "run", lambda argv, **kw: ran.append((argv, kw["input"])) or Done())
    assert clipboard.copy("écho", "linux") is True
    assert ran == [(["xclip", "-selection", "clipboard"], "écho".encode())]
    monkeypatch.setattr(clipboard.shutil, "which", lambda name: None)
    assert clipboard.copy("x", "linux") is False


def test_a_command_of_several_lines_is_written_with_plain_line_ends(probes, monkeypatch, capfdbinary):
    (probes / "recipes" / "two.yaml").write_text(
        "- id: probe-two\n  intent: Sonde zztwo\n  variants:\n    bash: |-\n      echo a\n      echo b\n", encoding="utf-8")
    monkeypatch.setattr("sys.stdin", io.StringIO("1\n"))
    assert main(["pick", "--shell", "bash", "--query=zztwo"]) == 0
    assert capfdbinary.readouterr().out == b"echo a\necho b\n"


def test_fzf_is_left_out_in_the_own_window_of_git_bash(monkeypatch):
    from shell_hub.commands import pick

    for name in ("HUB_NO_TTY", "HUB_NO_FZF", "HUB_PICKER"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(pick.shutil, "which", lambda name: "fzf")
    monkeypatch.setattr(pick, "in_git_bash_window", lambda: False)
    assert pick._ways() == ["fzf", "list"]
    monkeypatch.setattr(pick, "in_git_bash_window", lambda: True)
    assert pick._ways() == ["builtin", "list"]
    monkeypatch.setenv("HUB_PICKER", "fzf")  # asked for by name: the owner knows their terminal
    assert pick._ways() == ["fzf"]
