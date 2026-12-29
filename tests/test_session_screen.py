"""The lines a console shows, from the bytes it draws."""

import random

import pyte
import pytest

from shell_hub.sessions import screen as screens
from shell_hub.sessions.screen import Screen


def lines(data, cols=20, rows=5, before=b""):
    screen = Screen(cols, rows)
    screen.feed(before)
    screen.begin()
    screen.feed(data)
    return screen.written().lines


@pytest.mark.parametrize("data, expected", [
    (b"one\r\ntwo\r\n", ["one", "two"]),
    (b"no end of line", ["no end of line"]),
    (b"\x1b[31mred\x1b[0m and \x1b[1;4mbold\x1b[m\r\n", ["red and bold"]),
    (b" 10%\r 50%\r100%\r\n", ["100%"]),
    (b"abc\b\bX\r\n", ["aXc"]),
    (b"a\tb\r\n", ["a       b"]),
    (b"long gone\r\x1b[Kshort\r\n", ["short"]),
    (b"one\x1b[5Ctwo\r\n", ["one     two"]),
    ("é ü €\r\n".encode(), ["é ü €"]),
    ("e\u0301te\u0301\r\n".encode(), ["été"]),
    ("日本 ok\r\n".encode(), ["日本 ok"]),
    (b"\x1b]0;a title\x07text\x1b]8;;http://x\x1b\\link\r\n", ["textlink"]),
    (b"\x1b(Bplain\x1b=\r\n", ["plain"]),
    (b"\r\n\r\nafter\r\n\r\n", ["", "", "after"]),
    (b"", []),
])
def test_what_is_read(data, expected):
    assert lines(data) == expected


def test_a_line_cut_by_the_window_is_one_line():
    assert lines(b"x" * 47 + b"\r\nend\r\n") == ["x" * 47, "end"]
    assert lines(b"x" * 20 + b"\r\nend\r\n") == ["x" * 20, "end"]  # just as wide as the window


def test_absolute_places_count_from_the_top_of_the_window():
    """ConPTY says « row 3 », not « the next row »."""
    assert lines(b"\x1b[3;1Hfirst\x1b[4;1Hsecond\x1b[5;1H", before=b"$ a\r\n$ b\r\n") == ["first", "second"]


def test_what_left_the_screen_is_kept():
    data = b"".join(b"line %d\r\n" % i for i in range(100))
    assert lines(data, before=b"$ earlier\r\n" * 9) == [f"line {i}" for i in range(100)]


def test_a_full_screen_program_leaves_nothing():
    assert lines(b"before\r\n\x1b[?1049h\x1b[2J\x1b[Hvim ~ ~ ~\r\n\n\n\n\n\n\x1b[?1049lafter\r\n") == ["before", "after"]


def test_clear_then_text():
    assert lines(b"\x1b[2J\x1b[Hnew\r\n", before=b"old\r\nold\r\n$ cls\r\n") == ["new"]


def test_the_middle_of_a_flood_is_lost_and_counted(monkeypatch):
    monkeypatch.setattr(screens, "HEAD", 50)
    monkeypatch.setattr(screens, "TAIL", 100)
    screen = Screen(20, 5)
    screen.begin()
    screen.feed(b"".join(b"line %04d\r\n" % i for i in range(1000)))
    written = screen.written()
    assert written.lines[0] == "line 0000" and written.lines[-1] == "line 0999"
    assert written.lost + len(written.lines) == 1000
    assert written.lines[written.head] == f"line {written.head + written.lost:04}"


def test_cut_anywhere_the_drawing_is_the_same():
    data = ("é日\x1b[31mred\x1b[0m\r\n\x1b]633;E;ls\x07\x1b]9;9;C:\\x\x1b\\" + "word " * 9 + "\r\nend").encode()
    whole = lines(data)
    for size in (1, 2, 3, 7):
        screen = Screen(20, 5)
        screen.begin()
        for at in range(0, len(data), size):
            screen.feed(data[at:at + size])
        assert screen.written().lines == whole


def test_the_marks_come_at_their_place():
    seen = []
    screen = Screen(20, 5, lambda text: seen.append((text, screen.y)))
    screen.feed(b"a\r\n\x1b]133;C\x07b\r\n\x1b]133;D;0\x1b\\")
    assert seen == [("133;C", 1), ("133;D;0", 2)]


@pytest.mark.parametrize("seed", range(60))
def test_the_same_screen_as_a_real_terminal(seed):
    """Anything, drawn here and by pyte, gives the same screen. Without what pyte does not do as xterm."""
    dice = random.Random(seed)
    pieces = [
        lambda: dice.choice(["word ", "x" * dice.randint(1, 30), "é", "a b"]),
        lambda: dice.choice(["\r\n", "\r", "\n", "\b", "\t", "\r\n"]),
        lambda: f"\x1b[{dice.randint(1, 8)};{dice.randint(1, 22)}H",
        lambda: f"\x1b[{dice.randint(1, 4)}{dice.choice('CDGPXLM')}",
        lambda: f"\r\x1b[{dice.randint(1, 4)}{dice.choice('ABd')}",
        lambda: f"\x1b[{dice.randint(0, 2)}{dice.choice('KJ')}",
        lambda: dice.choice(["\x1bM", "\x1bD"]),
    ]
    ours, theirs = Screen(20, 6), pyte.Screen(20, 6)
    stream = pyte.Stream(theirs)
    for _ in range(80):
        piece = dice.choice(pieces)()
        ours.feed(piece.encode())
        stream.feed(piece)
        # After each piece: pyte moves lines wrongly when some were never looked at.
        assert [row.text.rstrip() for row in ours.rows] == [line.rstrip() for line in theirs.display]


@pytest.mark.parametrize("moved", ["\r\n", "\x1b[3;1H"])
def test_a_command_said_before_its_line_is_drawn(moved):
    """An old console under load: the mark of the start comes while the cursor is still after the prompt."""
    assert lines(f"echo a{moved}a\r\n".encode(), before=b"old\r\n$ ") == ["a"]
    assert lines(b"echo a\r\na\r\n", before=b"old\r\n" * 9 + b"$ ") == ["a"]  # at the bottom of the window
