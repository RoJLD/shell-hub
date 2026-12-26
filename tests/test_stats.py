import json
from datetime import datetime, timedelta, timezone

from shell_hub import usage
from shell_hub.cli import main


def _log(home, picks, name="usage.jsonl"):
    """picks: (days ago, id, shell)"""
    now = datetime.now(timezone.utc)
    lines = [json.dumps({"at": (now - timedelta(days=d)).isoformat(timespec="seconds"), "id": i, "shell": s})
             for d, i, s in picks]
    (home / name).write_text("\n".join(lines) + "\n", encoding="utf-8")


def _add_recipes(n):
    for i in range(n):
        assert main(["add", f"mine-{i}", "Something", "--any", f"echo {i}"]) == 0


def test_stats_by_shell_and_never(hub_home, capsys):
    _log(hub_home, [(1, "port-listen", "bash"), (0, "port-listen", "bash"), (0, "port-listen", "pwsh")])
    capsys.readouterr()
    assert main(["stats"]) == 0
    out = capsys.readouterr().out
    assert "3 picks over 2 days with use" in out
    assert out.index("bash: 2 picks") < out.index("pwsh: 1 picks")
    assert main(["stats", "--never"]) == 0
    assert "port-listen" not in capsys.readouterr().out
    assert main(["stats", "--never", "--shell", "cmd"]) == 0
    assert "port-listen" in capsys.readouterr().out


def test_gate_waits_for_thirty_days(hub_home, capsys):
    assert main(["stats", "--gate"]) == 0
    assert "too early to decide: 30 days left" in capsys.readouterr().out
    _log(hub_home, [(9, "port-listen", "bash")] * 50)
    assert main(["stats", "--gate"]) == 0
    out = capsys.readouterr().out
    assert "days measured   10 of 30" in out and "too early to decide: 20 days left" in out


def test_gate_verdict(hub_home, capsys):
    _log(hub_home, [(60, "port-listen", "bash")] * 500 + [(d, "port-listen", "bash") for d in range(29)])
    _add_recipes(20)
    main(["stats", "--gate"])
    out = capsys.readouterr().out
    assert "0.97" in out and "G1 does not hold" in out  # 29 picks in 30 days: the old ones do not count
    usage.record("port-listen", "bash")
    main(["stats", "--gate"])
    out = capsys.readouterr().out
    assert "recipes added   20 " in out and "G1 holds" in out


def test_empty_searches(hub_home, capsys):
    usage.record_empty("  Convertir   une vidéo ", "bash")
    usage.record_empty("convertir une vidéo", "pwsh")
    usage.record_empty("", "bash")
    usage.record_empty("login --password hunter2hunter2", "bash")
    capsys.readouterr()
    main(["stats", "--empty"])
    out = capsys.readouterr().out
    assert "2 searches found nothing" in out and "2  convertir une vidéo" in out
    assert "hunter2" not in (hub_home / "searches.jsonl").read_text(encoding="utf-8")
    assert usage.counts() == {}


def test_log_is_set_aside_and_only_the_newest_are_kept(hub_home, monkeypatch):
    monkeypatch.setattr(usage.time, "time_ns", lambda: 1700000000000000000)  # a clock that does not move
    monkeypatch.setattr(usage, "MAX_BYTES", 200)
    for i in range(40):
        usage.record(f"r{i}", "bash")
    assert len(list(hub_home.glob("usage-*.jsonl"))) == usage.KEEP_FILES
    ids = [e["id"] for e in usage.entries()]
    assert ids == [f"r{i}" for i in range(40 - len(ids), 40)] and len(ids) > 5


def test_prune(hub_home, capsys):
    _log(hub_home, [(50, "old", "bash")], "usage-1700000000000000000.jsonl")
    _log(hub_home, [(50, "old", "bash"), (1, "new", "bash")])
    capsys.readouterr()
    main(["stats", "--prune", "30"])
    assert "2 entries" in capsys.readouterr().out
    assert usage.counts() == {"new": 1} and not list(hub_home.glob("usage-*"))
    main(["stats", "--prune", "0"])
    assert usage.entries() == []


def test_a_broken_line_is_passed_over(hub_home):
    (hub_home / "usage.jsonl").write_bytes(
        b'{"at": "not a date", "id": "a"}\n{"id": "b"}\n\xff\xfe\n[1]\n'
        b'{"at": "2026-01-01T00:00:00+00:00", "id": "c", "shell": "bash"}\n')
    assert usage.counts() == {"c": 1}
