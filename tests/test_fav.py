from helpers import by_id

from shell_hub import favourites, groups, picker
from shell_hub.cli import main
from shell_hub.store import load, parse, read_favourites


def test_favourites_are_listed_in_the_order_they_were_pinned(hub_home, capsys):
    assert main(["fav"]) == 1
    assert main(["fav", "port-listen", "kill-pid"]) == 0
    assert main(["fav", "port-listen"]) == 0  # once only
    assert [r.id for r in favourites.ordered(load())] == ["port-listen", "kill-pid"]
    assert by_id(load(), "kill-pid").favourite
    capsys.readouterr()
    assert main(["fav"]) == 0
    assert capsys.readouterr().out.startswith("★ port-listen")
    assert main(["fav", "--remove", "port-listen"]) == 0
    assert read_favourites() == ["kill-pid"]


def test_an_unknown_id_changes_nothing(hub_home):
    assert main(["fav", "port-listen", "zz-nothing"]) == 2
    assert read_favourites() == []


def test_a_favourite_survives_the_other_marks_and_follows_a_new_name(hub_home):
    assert main(["add", "mine", "La mienne", "--any", "echo a"]) == 0
    assert main(["fav", "mine", "port-listen"]) == 0
    assert main(["verify", "kill-pid", "--shell", "bash"]) == 0
    assert main(["mv", "mine", "ours"]) == 0
    assert main(["mv", "port-listen", "who"]) == 0  # a seed: a copy of it, under another name
    assert read_favourites() == ["ours", "who"]
    assert main(["rm", "ours"]) == 0
    assert read_favourites() == ["who"]


def test_favourites_are_above_the_recipes_and_ctrl_f_changes_them(hub_home):
    assert main(["fav", "port-listen", "kill-pid"]) == 0
    recipes = load()
    above, failed = groups.read("bash", recipes)
    assert not failed
    p = picker.Picker(recipes, "bash", groups=above)
    assert [r.id for r in p.matches[:2]] == ["port-listen", "kill-pid"] and p.current().id == "port-listen"
    assert len({r.id for r in p.matches}) == len(p.matches)
    text = picker.frame(p, width=120)
    assert "FAVOURITES" in text[1] and "★" in text[2] and "RECIPES" in text[4]
    assert p.key(picker.decode_windows(lambda: "\x06")) is None  # Ctrl+F takes the first one off
    assert read_favourites() == ["kill-pid"] and p.current().id == "port-listen"
    p.key("ctrl-f")
    assert read_favourites() == ["kill-pid", "port-listen"] and p.matches[1].id == "port-listen"


def test_ctrl_f_pins_the_first_favourite_while_searching(hub_home):
    p = picker.Picker(load(), "bash", query="kill-pid")
    p.key("ctrl-f")
    assert read_favourites() == ["kill-pid"] and p.current().id == "kill-pid"
    p.key("ctrl-u")
    assert p.matches[0].id == "kill-pid" and p.headings[0] == "FAVOURITES"


def test_a_group_changed_keeps_the_place_of_its_provider():
    first, later = groups.Group("a", source="waiting"), groups.Group("b", source="favourites")
    assert groups.replaced([later], "waiting", [first]) == [first, later]
    assert groups.replaced([first, later], "favourites", []) == [first]


def test_a_script_says_how_many_steps_it_has():
    script = parse("- {id: s, intent: Faire, variants: {bash: [a, b]}}")[0]
    assert "Faire  (2 steps)  [s]" in picker.label(script, "bash")
