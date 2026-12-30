from helpers import by_id

from shell_hub import favourites
from shell_hub.cli import main
from shell_hub.store import load, read_favourites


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
