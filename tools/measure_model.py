"""Ask a model again for the PowerShell spelling of 26 seeds, that spelling hidden, and keep its answers.

    python tools/measure_model.py "claude -p" answers.json

Nothing proposed is run: each answer goes through the checks of `hub translate` (parameters, secrets, syntax, danger)
and is written down beside the known spelling, for a person to judge. The hub's own files are left alone: the refusals
are looked up in an empty folder. The model is asked from that empty folder too, away from any project's instructions.
What came out of it so far is in notes/translation-by-model.md.
"""

from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from shell_hub import translate
from shell_hub.proposal import review
from shell_hub.store import Recipe, StoreError, load, seeds_dir

IDS = ("wsl-list env-set env-get env-list path-show alias-create reload-profile list-hidden find-text find-file "
       "count-lines tail-follow disk-usage biggest-files json-field extract-archive file-hash git-clean-merged ps-list "
       "kill-pid kill-name which port-listen download dns-lookup http-headers").split()


def measure(recipe: Recipe, translator: str) -> dict:
    known = recipe.variants["pwsh"]
    hidden = copy.deepcopy(recipe)
    hidden.variants = {k: v for k, v in recipe.variants.items() if k.partition("@")[0] != "pwsh"}
    row: dict = {"id": recipe.id, "known": known}
    start = time.monotonic()
    try:
        answer = translate.propose(hidden, "pwsh", translator, quiet=True)
    except StoreError as exc:
        return {**row, "error": str(exc)}
    row.update(answer=answer, seconds=round(time.monotonic() - start, 1))
    found = translate.check(hidden, "pwsh", answer)
    if found:
        return {**row, "problems": found}
    seen = review(answer, "pwsh", recipe.id)
    return {**row, "problems": seen.problems, "effects": seen.effects, "read_by": seen.readers}


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    translator, out = sys.argv[1], Path(sys.argv[2]).resolve()
    seeds = {r.id: r for r in load(seeds_dir())}
    # On Windows a program the translator left behind may still hold the folder: that must not lose the answers.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as empty:
        os.environ["HUB_HOME"] = empty
        os.chdir(empty)
        with ThreadPoolExecutor(1 if "ollama" in translator else 4) as pool:
            rows = list(pool.map(lambda i: measure(seeds[i], translator), IDS))
        out.write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        os.chdir(out.parent)
    for row in rows:
        print(row["id"], "|", row.get("answer", row.get("error")), "|", "; ".join(row.get("problems", [])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
