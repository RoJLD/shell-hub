"""What must not be kept of a session: the lines that may hold a secret, and the commands made to show one.

It is a net, not a wall: a secret that looks like any other word goes through. That is why the outputs also have a
retention time, stay on this computer, and can be forgotten one by one.
"""

from __future__ import annotations

import re

from ..secrets import looks_secret

HIDDEN = "\x1a"  # stands for a line left out; a screen never holds this character

# Fingerprints, not secrets: git, docker, sha256sum and the like print them everywhere.
_FINGERPRINT = re.compile(
    r"\b(?:commit|tree|parent|object|index|merge|head is now at)[: ]+[0-9a-f]{40,64}\b"
    r"|\bsha(?:1|224|256|384|512)[:=-][0-9a-f]{40,128}\b"
    r"|^\s*[0-9a-f]{40,128}(?=[ \t]+[*]?\S)"  # a digest, then what it is the digest of
    r"|^SHA(?:1|256|384|512)\s+[0-9A-F]{40,128}(?=\s+\S)", re.IGNORECASE)

# More than `secrets.py` asks of a command line: an output shows whole environments and tables.
_SHOWN = (
    # GITHUB_TOKEN      abc123     as PowerShell lists its variables
    re.compile(r"(?i)^\s*[\w.-]*(?:password|passwd|passphrase|secret|token|api_?key|access_?key|account_?key"
               r"|private_?key|credential)[\w.-]*\s{2,}\S{6,}\s*$"),
    # SOME_KEY=abc123, DB_PASS=..., REDIS_AUTH: ...
    re.compile(r"\b[A-Z0-9_]*_(?:KEY|PASS|PWD|AUTH|PAT|CREDENTIALS?)[\"']?\s*[=:]\s*[\"']?[^\s\"']{6,}"),
    re.compile(r"(?i)^\s*(?:mot de passe|password|passphrase|contenu de la clé|key content)[^:=]{0,40}[:=]\s*\S+"),
)

_BLOCK = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----|PuTTY-User-Key-File-\d")
_BLOCK_END = re.compile(r"-----END [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----|^Private-MAC:")

# Their whole output is the secret, with nothing in it that says so.
_SHOWS_SECRETS = re.compile(
    r"(?ix)(?:^|[\s;|&(`\"'\\/])(?:"
    r"op(?:\.exe)?\s+(?:read|item\s+get|inject)|pass\s+show\b|gopass\s+show|bw(?:\.exe)?\s+(?:get|list|unlock|login)"
    r"|gh(?:\.exe)?\s+auth\s+(?:token|status\s.*(?:-t|--show-token))|glab\s+auth\s+status\s.*-t"
    r"|get-secret\b|get-credential\b|convertfrom-securestring\b"
    r"|az(?:\.cmd)?\s.*(?:get-access-token|secret\s+show|keys?\s+list|list-keys|credential)"
    r"|gcloud(?:\.cmd)?\s.*(?:print-(?:access|identity)-token|versions\s+access)"
    r"|aws(?:\.exe)?\s.*(?:get-secret-value|get-login-password|export-credentials|create-access-key|get-session-token"
    r"|assume-role|--with-decryption)"
    r"|vault(?:\.exe)?\s+(?:kv\s+get|read|login|token)|doppler\s+secrets|heroku\s+config|infisical\s+(?:secrets|export)"
    r"|(?:kubectl|oc|k)(?:\.exe)?\s.*\bsecrets?\b.*(?:-o|--output|jsonpath|template)|kubectl\s+create\s+token"
    r"|security\s+find-(?:generic|internet)-password|secret-tool\s+lookup|git\s+credential(?:-\w+)?\s+(?:fill|get)"
    r"|openssl\s+(?:rand|genrsa|genpkey|rsa|pkey)|pwgen\b|age-keygen\b|sops\s+(?:-d|--decrypt|decrypt|exec-env)"
    r"|ansible-vault\s+(?:view|decrypt)|netsh\s+wlan\s+.*key\s*=\s*clear|terraform\s+output\s.*(?:-raw|-json)"
    r")")
_SECRET_FILE = re.compile(
    r"(?i)(?:^|[\s;|&(\\/\"'=])(?:\.env(?:\.(?!example|sample|template|dist)[\w-]+)?|\.netrc|_netrc|\.pgpass|\.npmrc|\.pypirc"
    r"|\.git-credentials|\.vault-token|id_(?:rsa|dsa|ecdsa|ed25519)|\.aws[\\/]credentials|credentials\.(?:json|ya?ml)|secrets?\.(?:json|ya?ml|toml|env|txt)"
    r"|[\w.-]+\.(?:pem|key|pfx|p12|ppk|kdbx))(?=$|[\s;|&)\"'])")
_READER = re.compile(
    r"(?i)(?:^|[\s;|&(])(?:cat|bat|type|gc|get-content|less|more|head|tail|grep|rg|sls|select-string|strings|xxd"
    r"|format-hex|awk|sed|cut|sort|jq|yq|base64|printf|echo)(?:\.exe)?\s")

# A very long line is read in pieces, for some patterns look far back.
_PIECE, _OVERLAP = 4000, 400


def shows_secrets(command: str) -> bool:
    """Is this command made to print a secret, or does it read a file that holds some?"""
    return bool(_SHOWS_SECRETS.search(command) or (_SECRET_FILE.search(command) and _READER.search(command)))


def _leaks(line: str) -> bool:
    for start in range(0, max(1, len(line) - _OVERLAP), _PIECE - _OVERLAP):
        piece = line[start:start + _PIECE]
        if any(p.search(piece) for p in _SHOWN) or looks_secret(_FINGERPRINT.sub("#", piece)):
            return True
    return False


def hide(lines: list[str], cols: int = 0) -> tuple[list[str], int]:
    """The lines, each run of those that may hold a secret replaced by HIDDEN, and how many were left out.

    `cols` is the width of the window: two lines that fill it may be one, cut in the middle of a secret.
    """
    out: list[str] = []
    hidden = 0
    in_block = False
    seen: dict[str, bool] = {}  # an output repeats itself
    leaks = []
    for line in lines:
        if line not in seen:
            seen[line] = len(line) >= 6 and _leaks(line)
        leaks.append(seen[line])
    if cols:
        for i in range(len(lines) - 1):
            full = len(lines[i]) >= cols and lines[i + 1] and not (leaks[i] or leaks[i + 1])
            if full and _leaks(lines[i][-_OVERLAP:] + lines[i + 1][:_OVERLAP]):
                leaks[i] = leaks[i + 1] = True
    for line, leak in zip(lines, leaks, strict=True):
        begins = bool(_BLOCK.search(line))
        if in_block or begins or leak:
            in_block = (in_block or begins) and not _BLOCK_END.search(line)
            hidden += 1
            if not out or out[-1] != HIDDEN:
                out.append(HIDDEN)
        else:
            out.append(line)
    return out, hidden
