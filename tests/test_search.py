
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


def _recipe(**kw):
    from shell_hub.store import Recipe

    return Recipe(id=kw.pop("id", "x"), intent=kw.pop("intent", ""), variants={"any": kw.pop("command", "true")}, **kw)


def test_a_slip_of_the_keyboard_still_finds():
    from shell_hub.search import score

    docker = _recipe(id="docker-ps", intent="Lister les conteneurs")
    assert score("dokcer", docker) > 0  # two letters swapped
    assert score("dockr", docker) > 0  # one dropped
    assert score("conteneyrs", docker) > 0  # one changed
    assert score("rocker", docker) == 0  # the first letter must be right
    assert score("dog", docker) == 0  # too short to forgive
    assert score("docker", docker) > score("dokcer", docker)  # the right word still ranks first


def test_a_word_that_means_the_same_finds_in_both_languages():
    from shell_hub.search import rank, score

    wipe = _recipe(id="wipe-dir", intent="Supprimer un dossier et son contenu")
    other = _recipe(id="list-dir", intent="Lister un dossier")
    assert score("delete folder", wipe) > 0 and score("remove directory", wipe) > 0
    assert score("delete folder", other) == 0
    assert score("supprimer dossier", wipe) > score("delete folder", wipe)  # the word itself counts for more
    english = _recipe(id="kill-process", intent="Kill a process by name")
    assert score("tuer processus", english) > 0
    assert [r.id for r in rank("effacer repertoire", [other, wipe])] == ["wipe-dir"]


def test_synonym_groups_are_plain_words_without_accents():
    from shell_hub import synonyms
    from shell_hub.search import norm

    for group in synonyms.GROUPS:
        assert len(group) >= 2
        for word in group:
            assert word == norm(word) and " " not in word, word
    assert "supprimer" in synonyms.of("delete") and synonyms.of("zzz") == set()
