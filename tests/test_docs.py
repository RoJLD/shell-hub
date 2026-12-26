"""The recipes, the links and the commands written in the documentation hold."""

import re
import unicodedata
from pathlib import Path

import pytest
import yaml

from shell_hub.cli import main
from shell_hub.store import _recipe, problems

ROOT = Path(__file__).resolve().parent.parent
PAGES = [ROOT / "README.md", ROOT / "README.en.md", *sorted((ROOT / "docs").glob("*.md"))]


def anchors(page):
    text = re.sub(r"```.*?```", "", page.read_text(encoding="utf-8"), flags=re.DOTALL)
    out = set()
    for title in re.findall(r"^#+ (.+)$", text, re.MULTILINE):
        kept = "".join(c for c in title.lower() if c in " -_" or unicodedata.category(c)[0] in "LN")
        out.add(kept.replace(" ", "-"))
    return out


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_the_recipes_of_a_page_are_valid(page):
    recipes = []
    for block in re.findall(r"```yaml\n(.*?)```", page.read_text(encoding="utf-8"), re.DOTALL):
        recipes += [_recipe(raw, page) for raw in yaml.safe_load(block)]
    assert problems(recipes) == []


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_the_local_links_of_a_page_lead_somewhere(page):
    for link in re.findall(r"\]\(([^)]+)\)", page.read_text(encoding="utf-8")):
        if link.startswith("http"):
            continue
        name, _, anchor = link.partition("#")
        target = (page.parent / name).resolve() if name else page
        assert target.is_file(), link
        if anchor:
            assert anchor in anchors(target), link


def test_the_steps_of_the_guide_work(hub_home, capsys):
    guide = (ROOT / "docs" / "ecrire-une-recette.md").read_text(encoding="utf-8")
    blocks = re.findall(r"```yaml\n(.*?)```", guide, re.DOTALL)
    (hub_home / "recipes" / "mine.yaml").write_text("".join(blocks), encoding="utf-8")
    assert main(["check"]) == 0
    capsys.readouterr()
    assert main(["show", "search-in-logs", "--shell", "cmd", "-p", "word=erreur"]) == 0
    assert capsys.readouterr().out == 'findstr /n /c:"erreur" ".\\*.log"\n'
    assert main(["show", "commit-count", "--shell", "bash"]) == 0
    assert capsys.readouterr().out.endswith("# du plus actif au moins actif\n")
    assert main(["verify", "search-in-logs", "--shell", "cmd"]) == 0
    assert main(["verify", "search-in-logs", "--shell", "cmd", "--undo"]) == 0
