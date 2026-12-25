"""Patterns that mark a command line as likely to hold a secret.

Used when a recipe is added and when shell history is read: a line that
matches is never stored and never shown.
"""

from __future__ import annotations

import re

_PATTERNS = [
    re.compile(r"AKIA[0-9A-Z]{16}"),                                  # AWS access key id
    re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),                        # GitHub tokens
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),                           # API keys of the sk- family
    re.compile(r"xox[abprs]-[A-Za-z0-9-]{10,}"),                      # Slack tokens
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/-]{16,}"),
    re.compile(r"[a-z][a-z0-9+.-]*://[^/\s:@]+:[^/\s@]+@"),           # user:password@ in a URL
    re.compile(r"(?i)(--password|--passwd|--token|--secret|--api-key)[= ]\S+"),
    # NAME=value or $env:NAME = value where NAME says it is a secret
    re.compile(
        r"(?i)\b[\w-]*(password|passwd|secret|token|api[_-]?key|private[_-]?key|credential)[\w-]*"
        r"\s*[=:]\s*['\"]?[^\s'\"$%{<]{6,}"
    ),
    re.compile(r"\b[A-Fa-f0-9]{40,}\b"),                              # long hex blobs
    re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\."),       # JWT
]


def looks_secret(text: str) -> bool:
    """True when the text matches one of the secret patterns."""
    return any(p.search(text) for p in _PATTERNS)
