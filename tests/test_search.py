
from helpers import by_id

from shell_hub.search import rank, score
from shell_hub.store import Recipe, load


def test_search_ignores_accents_and_needs_every_word(hub_home):
    recipes = load()
    assert rank("ecoute port", recipes, "pwsh")[0].id == "port-listen"
    assert rank("reseau", recipes, "bash")
    assert rank("port licorne", recipes, "bash") == []
    assert score("Get-NetTCP", by_id(recipes, "port-listen"), "bash") == 0
    assert score("Get-NetTCP", by_id(recipes, "port-listen"), "pwsh") > 0


def test_rank_prefers_the_most_used_on_ties():
    a = Recipe(id="a", intent="same words", variants={"any": "x"})
    b = Recipe(id="b", intent="same words", variants={"any": "y"})
    assert [r.id for r in rank("same", [a, b], "bash", {"b": 3})] == ["b", "a"]


def test_exact_word_ranks_first(hub_home):
    assert rank("port", load(), "pwsh")[0].id == "port-listen"
