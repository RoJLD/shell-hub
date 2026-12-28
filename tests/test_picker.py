from helpers import by_id

from shell_hub import picker
from shell_hub.store import Recipe, load


def _three():
    return [
        Recipe(id="list-files", intent="Lister les fichiers", variants={"any": "ls"}, tags=["fichiers"], verified=["bash"]),
        Recipe(id="wipe-dir", intent="Vider un dossier", variants={"bash": "rm -rf {{path}}/*"}, danger=True,
               notes="Sans corbeille."),
        Recipe(id="disk-free", intent="Voir la place libre", variants={"any": "df -h"}),
    ]


def test_typing_narrows_and_backspace_widens():
    p = picker.Picker(_three(), "bash")
    assert len(p.matches) == 3
    for char in "vider":
        assert p.key(char) is None
    assert [r.id for r in p.matches] == ["wipe-dir"]
    p.key("backspace")
    p.key("ctrl-u")
    assert len(p.matches) == 3 and p.query == ""


def test_arrows_stay_inside_the_list_and_enter_chooses():
    p = picker.Picker(_three(), "bash")
    p.key("up")
    assert p.selected == 0
    for _ in range(9):
        p.key("down")
    assert p.selected == 2
    assert p.key("enter") == "choose"
    assert p.current().id == p.matches[2].id


def test_enter_does_nothing_when_nothing_matches_and_escape_cancels():
    p = picker.Picker(_three(), "bash", query="zzz")
    assert p.matches == [] and p.current() is None
    assert p.key("enter") is None
    assert "nothing matches" in "\n".join(picker.frame(p))
    assert p.key("escape") == "cancel"
    assert picker.Picker(_three(), "bash").key("ctrl-g") == "cancel"


def test_frame_shows_marks_tags_and_the_selected_command():
    p = picker.Picker(_three(), "bash", query="")
    lines = picker.frame(p, width=100)
    text = "\n".join(lines)
    assert lines[0].startswith("hub> ") and "3 of 3" in lines[0]
    assert "[list-files]" in text and "#fichiers" in text
    assert any(line.startswith("> ") for line in lines[1:4])
    verified = next(line for line in lines if "[list-files]" in line)
    danger = next(line for line in lines if "[wipe-dir]" in line)
    assert "✓" in verified and "!" in danger and "✓" not in danger
    p.key("w"), p.key("i"), p.key("p")
    assert "rm -rf {{path}}/*" in "\n".join(picker.frame(p))


def test_frame_keeps_its_height_and_cuts_long_lines():
    p = picker.Picker(_three(), "bash")
    full = picker.frame(p, width=100)
    p.key("z"), p.key("z")
    assert len(picker.frame(p, width=100)) == len(full)
    p.key("tab")
    assert len(picker.frame(p, width=30)) == len(full)
    assert all(len(line) < 30 for line in picker.frame(p, width=30))


def test_details_show_where_it_was_checked_and_the_note():
    p = picker.Picker(_three(), "bash", query="vider")
    p.key("tab")
    text = "\n".join(picker.frame(p, width=120))
    assert "checked in: nowhere yet" in text and "deletes or overwrites" in text and "Sans corbeille." in text


def test_the_list_follows_the_selection_past_the_last_row(hub_home):
    recipes = [r for r in load() if r.variant_for("bash")]
    p = picker.Picker(recipes, "bash")
    for _ in range(picker.ROWS + 3):
        p.key("down")
    rows = picker.frame(p)[1: 1 + picker.ROWS]
    assert rows[-1].startswith("> ") and p.current().id in rows[-1]
    assert by_id(recipes, p.current().id)


def _keys(text):
    chars = iter(text)
    return lambda: next(chars)


def test_posix_keys():
    assert picker.decode_posix(_keys("\x1b[A"), lambda: True) == "up"
    assert picker.decode_posix(_keys("\x1bOB"), lambda: True) == "down"
    assert picker.decode_posix(_keys("\x1b[1;5C"), lambda: True) == "ignored"
    assert picker.decode_posix(_keys("\x1b"), lambda: False) == "escape"
    assert picker.decode_posix(_keys("\r"), lambda: False) == "enter"
    assert picker.decode_posix(_keys("\x7f"), lambda: False) == "backspace"
    assert picker.decode_posix(_keys("é"), lambda: False) == "é"
    assert picker.decode_posix(_keys("\x01"), lambda: False) == "ignored"


def test_windows_keys():
    assert picker.decode_windows(_keys("\xe0H")) == "up"
    assert picker.decode_windows(_keys("\x00P")) == "down"
    assert picker.decode_windows(_keys("\xe0S")) == "ignored"
    assert picker.decode_windows(_keys("\x08")) == "backspace"
    assert picker.decode_windows(_keys("\r")) == "enter"
    assert picker.decode_windows(_keys("\x1b")) == "escape"
    assert picker.decode_windows(_keys("a")) == "a"


def test_no_terminal_means_unavailable(monkeypatch):
    import pytest

    monkeypatch.setenv("HUB_NO_TTY", "1")
    with pytest.raises(picker.Unavailable):
        picker.run(picker.Picker(_three(), "bash"))


def test_ctrl_y_chooses_for_the_clipboard():
    p = picker.Picker(_three(), "bash")
    assert p.key("ctrl-y") == "choose" and p.copy is True
    q = picker.Picker(_three(), "bash")
    assert q.key("enter") == "choose" and q.copy is False
    assert picker.decode_posix(_keys("\x19"), lambda: False) == "ctrl-y"
    assert picker.decode_windows(_keys("\x19")) == "ctrl-y"
