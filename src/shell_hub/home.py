"""Where the hub keeps its files. Apart from store.py, which needs PyYAML."""

from __future__ import annotations

import os
from pathlib import Path


def hub_home() -> Path:
    """Where the hub keeps its files: $HUB_HOME, else ~/.hub."""
    return Path(os.environ.get("HUB_HOME") or Path.home() / ".hub")
