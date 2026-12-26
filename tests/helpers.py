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


def fake_model(tmp_path, answers, name="fake_answers"):
    """A translator that answers by what the question holds: {text found in the question: answer}.

    `asked` gives back the questions it got.
    """
    folder = tmp_path / f"{name}.asked"
    folder.mkdir(exist_ok=True)
    script = tmp_path / f"{name}.py"
    script.write_text(
        "import os, sys, time\nsys.stdin.reconfigure(encoding='utf-8')\nsys.stdout.reconfigure(encoding='utf-8')\n"
        "prompt = sys.stdin.read()\n"
        f"name = os.path.join({str(folder)!r}, f'{{time.time_ns()}}-{{os.getpid()}}')\n"
        "with open(name, 'w', encoding='utf-8') as f: f.write(prompt)\n"
        f"for text, answer in {ascii(answers)}.items():\n"
        "    if text in prompt:\n        sys.stdout.write(answer)\n        sys.exit(0)\n"
        "sys.exit('no answer for this question')\n", encoding="utf-8")
    return f'"{sys.executable}" "{script}"'


def asked(tmp_path, name="fake_answers"):
    """The questions a `fake_model` got, oldest first."""
    return [p.read_text(encoding="utf-8") for p in sorted((tmp_path / f"{name}.asked").iterdir())]
