import time

import pytest

from shell_hub.secrets import looks_secret

# The tokens are made up and cut in two, so that no secret scanner takes this file for a leak.
MIXED = "aB3dE5gH7jK9mN1pQ3rS5tU7vW9xY1zA3cD5"
HEX = "0123456789abcdef"


@pytest.mark.parametrize("line", [
    "export GITHUB_TOKEN=ghp_abcdefghijklmnopqrstuvwxyz0123456789",
    '$env:API_KEY = "abcd1234efgh"',
    "curl -H 'Authorization: Bearer abcdefghijklmnopqrstuvwxyz' https://example.com",
    "git clone https://alice:hunter2pass@example.com/repo.git",
    "mysql --password=hunter2 -u root",
])
def test_secrets_are_seen(line):
    assert looks_secret(line)


@pytest.mark.parametrize("prefix, rest", [
    ("ASIA", "ABCDEFGHIJKLMNOP"), ("glp" + "at-", MIXED), ("glr" + "t-", MIXED), ("npm" + "_", MIXED),
    ("pypi" + "-", MIXED), ("h" + "f_", MIXED), ("gs" + "k_", MIXED), ("sk" + "_live_", MIXED),
    ("whs" + "ec_", MIXED), ("xo" + "xb-", "123456789012-" + MIXED), ("xap" + "p-1-", MIXED),
    ("AI" + "za", MIXED[:35]), ("GOC" + "SPX-", MIXED), ("ya" + "29.", MIXED), ("dck" + "r_pat_", MIXED),
    ("do" + "p_v1_", HEX * 4), ("hv" + "s.", MIXED), ("da" + "pi", HEX * 2), ("shp" + "at_", HEX * 2),
    ("S" + "G.", MIXED[:22] + "." + MIXED), ("S" + "K", HEX * 2), ("ATA" + "TT3", MIXED),
    ("tsk" + "ey-auth-", MIXED), ("lin" + "_api_", MIXED), ("12345678" + "9:AA", MIXED),
    ("AGE-SECRET" + "-KEY-1", "QPZRY9X8GF2TVDW0S3JN54KH"),
])
def test_tokens_are_seen_by_their_prefix(prefix, rest):
    assert looks_secret(f"tool run {prefix}{rest} now")
    assert not looks_secret(f"tool run {prefix} now")


@pytest.mark.parametrize("kind", ["", "RSA ", "EC ", "OPENSSH ", "ENCRYPTED ", "PGP "])
def test_private_keys_are_seen(kind):
    block = " BLOCK" if kind == "PGP " else ""
    assert looks_secret(f"echo '-----BEGIN {kind}PRIVATE" + f" KEY{block}-----' > id")
    assert not looks_secret(f"echo '-----BEGIN {kind}PUBLIC KEY{block}-----' > id.pub")


@pytest.mark.parametrize("line", [
    "psql postgres://app:s3cr3t@db.example.com/base",
    "psql POSTGRES://app:s3cr3t@db.example.com/base",
    "redis-cli -u redis://:s3cr3t@localhost:6379",
    "curl https://hooks.slack.com" + "/services/T000/B000/XXXX",
    "curl 'https://x.blob.core.windows.net/c/f?sv=2024&sig=abcdefghij%2Bklmnop'",
    "curl -H 'Authorization: Basic YWxpY2U6aHVudGVyMg==' https://example.com",
    "curl -u alice:hunter2 https://example.com",
    "curl -sSu alice:hunter2 https://example.com",
    "curl --user 'alice:hunter2' https://example.com",
    "sshpass -p hunter2 ssh alice@example.com",
    "mysql -u root -phunter2 base",
    "docker login -u alice -p hunter2 registry.example.com",
    "az login --service-principal -u app -p hunter2",
    "PGPASSWORD=abc psql -h db",
    "tool --db-password hunter2",
    "tool --api-key 'a b c'",
    "tool --password '$ecret99'",
    "Connect-Thing -Password hunter2",
    'ConvertTo-SecureString "hunter2" -AsPlainText -Force',
    "sqlcmd 'Server=db;User=sa;Pwd=hunter2;'",
    'curl -d \'{"password": "hunter22"}\' https://example.com',
])
def test_secrets_given_to_a_command_are_seen(line):
    assert looks_secret(line)


@pytest.mark.parametrize("line", [
    "git status",
    'export {{name}}="{{value}}"',
    "kubectl get pods -A",
    "echo %PATH:;=&echo.%",
    "git log --oneline --graph --decorate -n 30",
    # The value is named, not written.
    'curl -H "Authorization: Bearer $TOKEN" https://example.com',
    "curl -u alice:$PASSWORD https://example.com",
    "psql postgres://app:$PGPASS@db.example.com/base",
    "psql postgres://app:{{password}}@db.example.com/base",
    'tool --password "$PASSWORD"',
    "tool --token %TOKEN%",
    "tool --token {{token}}",
    "tool --token <token>",
    "tool --token $(pass show tool)",
    "tool --password $env:TOOL_PASSWORD",
    "PGPASSWORD=$PASS psql -h db",
    # Near misses.
    "docker login --password-stdin registry.example.com",
    "docker login -u alice registry.example.com",
    "docker run -p 8080:80 nginx",
    "mysql -u root -p base",
    "curl -u alice https://example.com",
    "curl -o out.txt http://localhost:8080/path",
    "ssh -p 2222 alice@example.com",
    "scp a.txt alice@example.com:/srv/a.txt",
    "git clone git@github.com:owner/repo.git",
    "mkdir -p src/token",
    "cat ~/.ssh/id_ed25519.pub",
    "grep -rn password src",
    "npm run sk-build",
    "ConvertTo-SecureString -String $plain -AsPlainText -Force",
])
def test_plain_commands_are_not_secrets(line):
    assert not looks_secret(line)


@pytest.mark.parametrize("piece", ["a-", "a", "token-", "http://a:", "curl -u ", "mysql -p ", "docker login ", "eyJ"])
def test_a_long_line_is_read_quickly(piece):
    start = time.perf_counter()
    looks_secret(piece * (20000 // len(piece)))
    assert time.perf_counter() - start < 2
