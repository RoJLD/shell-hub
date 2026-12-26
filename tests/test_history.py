

from shell_hub import history
from shell_hub.cli import main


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
