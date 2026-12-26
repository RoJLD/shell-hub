import pytest

from shell_hub import guess
from shell_hub.store import Recipe


def _guess(command, shell="bash"):
    return {g.name: g.value for g in guess.parameters(command, shell)}


@pytest.mark.parametrize("shell, command, expected", [
    ("bash", "ssh deploy@web.example.org -p 2222", {"host": "deploy@web.example.org", "port": "2222"}),
    ("bash", "curl -s 'https://example.org/a?b=1&c=2' | jq .name", {"url": "https://example.org/a?b=1&c=2"}),
    ("bash", "lsof -i :8080", {"port": "8080"}),
    ("bash", "curl localhost:3000/health", {}),
    ("bash", "nc -z localhost 443", {}),
    ("bash", "cp ./a.txt /srv/b", {"path": "./a.txt", "path2": "/srv/b"}),
    ("bash", 'tail -n 50 "/var/log/my app.log" 2>/dev/null', {"count": "50", "path": "/var/log/my app.log"}),
    ("bash", 'tar --file="my dir/x.tar" -x', {}),
    ("bash", 'tar --file="/my dir/x.tar" -x', {"path": "/my dir/x.tar"}),
    ("bash", "tool --port=9000 --out=report.csv", {"port": "9000", "path": "report.csv"}),
    ("bash", 'git commit -m "first words"', {"message": "first words"}),
    ("bash", "git push origin feature/one", {}),
    ("bash", "ls *.py $HOME/x", {}),
    ("bash", "/usr/bin/env FOO=1 bar", {}),
    ("bash", "cat notes.md && rm notes.md", {"path": "notes.md"}),
    ("pwsh", "Get-Content C:\\logs\\app.log -Tail 20", {"path": "C:\\logs\\app.log", "count": "20"}),
    ("pwsh", "Get-NetTCPConnection -LocalPort 3000", {"port": "3000"}),
    ("pwsh", "docker run `\n  -v C:\\data `\n  img", {"path": "C:\\data"}),
    ("cmd", "ipconfig /all", {}),
])
def test_guesses(shell, command, expected):
    assert _guess(command, shell) == expected
    # With its default values the recipe gives back the line that was typed.
    text, params = guess.template(command, guess.parameters(command, shell))
    assert Recipe("x", "x", {shell: text}, params=params).render(shell) == command


def test_the_same_value_is_one_parameter():
    command = "cat notes.md && rm notes.md"
    assert guess.template(command, guess.parameters(command, "bash"))[0] == "cat {{path}} && rm {{path}}"


@pytest.mark.parametrize("command, expected", [
    ("rm -r build", True), ("sudo rm x", True), ("git reset --hard HEAD~1", True), ("git push --force", True),
    ("Remove-Item x", True), ("docker run --rm img", False), ("npm run farm", False), ("git push origin main", False),
])
def test_dangerous(command, expected):
    assert guess.dangerous(command) is expected


def test_slug():
    assert guess.slug("Démarrer le serveur, vite !", set()) == "demarrer-le-serveur-vite"
    assert guess.slug("Démarrer", {"demarrer"}) == "demarrer-2"
