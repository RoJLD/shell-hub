import io
import subprocess
import sys
from pathlib import Path

import pytest

from shell_hub import translate, usage
from shell_hub.cli import main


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


def test_shell_init_scripts(hub_home, capsys):
    for shell, marker in (("pwsh", "Set-PSReadLineKeyHandler"), ("bash", "bind -x"), ("zsh", "bindkey")):
        assert main(["shell-init", shell]) == 0
        assert marker in capsys.readouterr().out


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
