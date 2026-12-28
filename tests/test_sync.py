"""hub sync, against a bare repo in a folder."""

import subprocess

import pytest
from helpers import by_id

from shell_hub.cli import main
from shell_hub.commands import sync
from shell_hub.store import load


def git(folder, *args):
    done = subprocess.run(["git", "-C", str(folder), *args], check=True, capture_output=True, text=True, encoding="utf-8")
    return done.stdout


@pytest.fixture
def remote(tmp_path, monkeypatch):
    monkeypatch.setenv("HUB_NO_TTY", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "test")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "test@example.com")
    path = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "trunk", str(path)], check=True)
    return path


@pytest.fixture
def machine(tmp_path, monkeypatch):
    def use(name):
        monkeypatch.setenv("HUB_HOME", str(tmp_path / name))
        return tmp_path / name
    return use


def add(recipe_id, command="run"):
    assert main(["add", recipe_id, "i", "--any", command]) == 0


def test_two_machines_share_a_store(remote, machine):
    one = machine("one")
    add("first")
    (one / "usage.jsonl").write_text("{}\n", encoding="utf-8")
    assert main(["sync", "init", "--remote", str(remote)]) == 0
    branch = git(one, "symbolic-ref", "--short", "HEAD").strip()
    assert set(git(remote, "ls-tree", "-r", "--name-only", branch).split()) == {".gitignore", "recipes/local.yaml"}

    machine("two")
    assert main(["sync", "init", "--remote", str(remote)]) == 0
    assert by_id(load(), "first")
    assert main(["verify", "ssh-key-create", "--shell", "bash"]) == 0
    assert main(["sync"]) == 0

    machine("one")
    assert main(["mv", "first", "--file", "work"]) == 0
    assert main(["sync"]) == 0
    assert by_id(load(), "ssh-key-create").is_verified("bash")
    assert main(["sync"]) == 0
    assert main(["sync", "status"]) == 0


def test_a_new_store_with_nothing_in_it(remote, machine):
    machine("one")
    assert main(["sync"]) == 2
    assert main(["sync", "init"]) == 0
    assert main(["sync", "init", "--remote", str(remote)]) == 0
    assert main(["sync", "status"]) == 0


def test_a_conflict_changes_nothing_here(remote, machine, capsys):
    for name in ("one", "two"):
        machine(name)
        if name == "one":
            add("shared", "run")
        assert main(["sync", "init", "--remote", str(remote)]) == 0
    machine("one")
    assert main(["mv", "shared", "by-one"]) == 0
    assert main(["sync"]) == 0
    two = machine("two")
    assert main(["mv", "shared", "by-two"]) == 0
    before = (two / "recipes" / "local.yaml").read_text(encoding="utf-8")
    assert main(["sync"]) == 2
    assert "recipes/local.yaml" in capsys.readouterr().err
    assert (two / "recipes" / "local.yaml").read_text(encoding="utf-8") == before
    assert not (two / ".git" / "rebase-merge").exists()


SECRET = "ghp_" + "a1B2" * 6


@pytest.mark.parametrize("text", [
    f"- {{id: leak, intent: i, variants: {{any: 'x {SECRET}'}}}}\n",
    "- {id: leak, intent: i, variants: {any: 'x {{token}}'}, params: {token: {default: abcdef123456}}}\n",
    f"# {SECRET}\n[]\n",
])
def test_a_secret_is_never_committed_nor_shown(remote, machine, capsys, text):
    one = machine("one")
    assert main(["sync", "init", "--remote", str(remote)]) == 0
    path = one / "recipes" / "local.yaml"
    path.write_text(text, encoding="utf-8")
    head = git(one, "rev-parse", "HEAD")
    assert main(["sync"]) == 2
    err = capsys.readouterr().err
    assert "recipes/local.yaml" in err and SECRET not in err and "abcdef123456" not in err
    assert git(one, "rev-parse", "HEAD") == head
    assert main(["sync", "--not-secret"]) == 0
    assert git(one, "rev-parse", "HEAD") != head


def test_the_help_of_a_parameter_named_token_is_not_a_secret(remote, machine):
    one = machine("one")
    assert main(["sync", "init", "--remote", str(remote)]) == 0
    (one / "recipes" / "local.yaml").write_text(
        "- {id: call, intent: i, variants: {any: 'x {{token}}'}, params: {token: {help: Valeur du jeton}}}\n",
        encoding="utf-8")
    assert main(["sync"]) == 0


def test_a_secret_left_in_the_history_is_not_sent(remote, machine, capsys):
    one = machine("one")
    assert main(["sync", "init", "--remote", str(remote)]) == 0
    path = one / "recipes" / "local.yaml"
    path.write_text(f"# {SECRET}\n[]\n", encoding="utf-8")
    git(one, "add", "recipes")
    git(one, "commit", "-q", "-m", "by hand")
    path.write_text("[]\n", encoding="utf-8")
    sent = git(remote, "rev-list", "--all", "--count")
    assert main(["sync"]) == 2
    err = capsys.readouterr().err
    assert "commit " in err and SECRET not in err
    assert git(remote, "rev-list", "--all", "--count") == sent
    git(one, "reset", "--soft", "origin/" + git(one, "symbolic-ref", "--short", "HEAD").strip())  # the advice given
    assert main(["sync"]) == 0


def test_nothing_goes_to_a_public_repo(remote, machine, monkeypatch, capsys):
    machine("one")
    add("first")
    monkeypatch.setattr(sync, "is_public", lambda address: True)
    assert main(["sync", "init", "--remote", str(remote)]) == 2
    assert "anyone can read" in capsys.readouterr().err
    assert git(remote, "rev-list", "--all", "--count").strip() == "0"
    assert main(["sync", "--public"]) == 0


@pytest.mark.parametrize("remote_address, expected", [
    ("git@example.com:me/store.git", "https://example.com/me/store.git"),
    ("ssh://git@example.com:2222/me/store.git", "https://example.com/me/store.git"),
    ("ssh://git@example.com/me/store.git", "https://example.com/me/store.git"),
    ("https://name:word@example.com/me/store.git", "https://example.com/me/store.git"),
    ("/srv/store.git", None), (r"D:\store.git", None), (r"\\server\store.git", None),
])
def test_public_address(remote_address, expected):
    assert sync.public_address(remote_address) == expected
