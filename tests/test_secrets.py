
import pytest

from shell_hub.secrets import looks_secret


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
