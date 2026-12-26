"""Shared by the test files."""

import sys


def by_id(recipes, recipe_id):
    return next(r for r in recipes if r.id == recipe_id)


def fake_translator(tmp_path, answer):
    script = tmp_path / "fake_model.py"
    script.write_text(
        "import sys\nprompt = sys.stdin.read()\nassert 'Translate a shell command' in prompt\n"
        f"sys.stdout.write({answer!r})\n", encoding="utf-8")
    return f'"{sys.executable}" "{script}"'
