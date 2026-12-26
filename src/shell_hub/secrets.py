"""Patterns that mark a command line as likely to hold a secret.

Used when a recipe is added and when shell history is read: a line that
matches is never stored and never shown.

A name in place of the value (`$TOKEN`, `%TOKEN%`, `{{token}}`, `<token>`) is not a secret: it is how a command
should be written.
"""

from __future__ import annotations

import re

# What a shell or a recipe replaces by the value. Between single quotes `$TOKEN` is plain text, so a possible secret.
_NAMED = r"""(?!"?(?:\$[\w{(]|%[A-Za-z_]\w*%)|["']?(?:\{\{|<))"""
# The value of an option: up to the next space, or up to the closing quote.
_VALUE = _NAMED + r"""(?:"[^"]+"|'[^']+'|[^\s'"]\S*)"""

_PATTERNS = [
    # Tokens told by their own prefix.
    re.compile(r"(?:AKIA|ASIA|ABIA|ACCA)[0-9A-Z]{16}"),             # AWS access key ids
    re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),                      # GitHub
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bgl(?:pat|ptt|cbt|dt|ft|rt|imt|agent|oas|soat|ffct)-[A-Za-z0-9_.-]{20,}"),  # GitLab
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),                           # API keys of the sk- family
    re.compile(r"\b(?:gsk|xai|pplx|r8|hf|api_org)[_-][A-Za-z0-9]{20,}"),  # Groq, xAI, Perplexity, Replicate, HF
    re.compile(r"\b(?:sk|rk|pk)_(?:live|test|prod)_[A-Za-z0-9]{10,}"),    # Stripe and its imitators
    re.compile(r"\bwhsec_[A-Za-z0-9+/=]{16,}"),
    re.compile(r"xox[abeoprs][.-][A-Za-z0-9.-]{10,}"),              # Slack
    re.compile(r"\bxapp-\d-[A-Za-z0-9-]{10,}"),
    re.compile(r"\bAIza[A-Za-z0-9_-]{35}"),                           # Google: API key, OAuth
    re.compile(r"\b(?:GOCSPX-|ya29\.)[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bnpm_[A-Za-z0-9]{30,}"),
    re.compile(r"\bpypi-[A-Za-z0-9_-]{30,}"),
    re.compile(r"\brubygems_[a-f0-9]{40,}"),
    re.compile(r"\bdckr_(?:pat|oat)_[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bdo[opr]_v1_[a-f0-9]{40,}"),                        # DigitalOcean
    re.compile(r"\bhv[sbr]\.[A-Za-z0-9_-]{20,}"),                     # Vault
    re.compile(r"\bdapi[a-f0-9]{32}"),                                # Databricks
    re.compile(r"\bshp(?:at|ca|pa|ss)_[A-Fa-f0-9]{32}"),              # Shopify
    re.compile(r"\bSG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}"),      # SendGrid
    re.compile(r"\bSK[a-f0-9]{32}\b"),                                # Twilio
    re.compile(r"\bATATT3[A-Za-z0-9_=-]{20,}"),                       # Atlassian
    re.compile(r"\b(?:lin_api|ntn|figd|PMAK|sbp|tskey-[a-z]+|tfp)[_-][A-Za-z0-9_-]{20,}"),
    re.compile(r"\b\d{8,10}:AA[A-Za-z0-9_-]{32,}"),                   # Telegram bots
    re.compile(r"AGE-SECRET-KEY-1[A-Z0-9]{20,}"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\."),     # JWT
    re.compile(r"\b[A-Fa-f0-9]{40,}\b"),                              # long hex blobs
    # Private keys: PEM, OpenSSH, PGP, PuTTY.
    re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----"),
    re.compile(r"PuTTY-User-Key-File-\d"),
    # Addresses that open a door by themselves.
    re.compile(r"(?i)\b[a-z][a-z0-9+.-]{0,30}://[^/\s:@'\"]{0,200}:" + _NAMED + r"[^/\s@]+@"),  # user:password@
    re.compile(r"(?i)\bhooks\.slack\.com/(?:services|workflows|triggers)/\w"),
    re.compile(r"(?i)\bdiscord(?:app)?\.com/api/webhooks/\d"),
    re.compile(r"(?i)\.webhook\.office\.com/webhookb2/\w"),
    re.compile(r"(?i)[?&](?:sig|signature|x-amz-signature|x-goog-signature|access_token|auth|key)="
               r"[A-Za-z0-9%+/_-]{16,}"),
    # HTTP headers.
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/-]{16,}"),
    re.compile(r"(?i)\bauthorization['\"]?\s*[:=]\s*['\"]?(?:basic|token|digest)\s+[A-Za-z0-9._~+/=-]{6,}"),
    # Options that take a secret.
    re.compile(r"(?i)(?<![\w-])--?(?:[a-z0-9]+-)*(?:password|passwd|passphrase|token|secret|api-?key|access-key"
               r"|secret-key|private-key-data)(?:\s*=\s*|\s*:\s*|\s+)" + _VALUE),
    re.compile(r"\bcurl(?:\.exe)?\s(?:[^|;]{0,500}\s)?(?:-[a-zA-Z]*u\s*|--(?:proxy-)?user[= ]\s*)['\"]?[^\s:'\"-][^\s:'\"]*:"
               + _NAMED + r"[^\s'\"]+"),
    re.compile(r"\bsshpass\s+(?:-\w+\s+)*-p\s*" + _VALUE),
    re.compile(r"\b(?:mysql|mysqldump|mysqladmin|mariadb|mariadb-dump)(?:\.exe)?\s(?:[^|;]{0,500}\s)?-p" + _VALUE),
    re.compile(r"\b(?:docker|podman|helm|oras|az|crane|skopeo)\s+(?:\w+\s+)?login\s(?:[^|;]{0,500}\s)?-p[= ]?\s*" + _VALUE),
    re.compile(r"(?i)\bConvertTo-SecureString\s+(?:-String\s+)?" + r"(?!-)" + _VALUE + r".*-AsPlainText"),
    # NAME=value or $env:NAME = value where NAME says it is a secret
    re.compile(
        r"(?i)(?:password|passwd|passphrase|secret|token|api[_-]?key|access[_-]?key|account[_-]?key|private[_-]?key"
        r"|credential)[\w-]{0,64}['\"]?\s*[=:]\s*['\"]?[^\s'\"$%{<]{6,}"
    ),
    re.compile(r"\b(?:PGPASSWORD|MYSQL_PWD|SSHPASS|REDISCLI_AUTH)\s*=\s*" + _VALUE),
    re.compile(r"(?i)[;\"'\s](?:pwd|password)\s*=" + _NAMED + r"[^;\s\"'$%{<]{4,}(?=;)"),    # connection strings
]


def looks_secret(text: str) -> bool:
    """True when the text matches one of the secret patterns."""
    return any(p.search(text) for p in _PATTERNS)
