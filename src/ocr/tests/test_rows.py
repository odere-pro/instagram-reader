from pathlib import Path

import pytest

from kernel.models import OcrLine, Segment, Transcript
from ocr.read import read_frames, without_subtitles

pytestmark = pytest.mark.req("RS-06")

TOPICS = [
    "Router", "Memory", "Planner", "Critic", "Budget", "Sandbox", "Ledger", "Harvest", "Compass",
    "Lantern", "Voltage", "Quarry", "Tunnel", "Orchid", "Glacier", "Pepper", "Magnet", "Violin",
    "Saddle", "Kernel", "Walnut", "Dynamo", "Feather", "Bishop", "Cobalt", "Juniper", "Nectar",
    "Plasma", "Timber", "Zephyr",
]
PAGE = 10


def read(screens: list[list[str]]) -> list[OcrLine]:
    def engine(path: str):
        cells = [
            ([[0, 40 * n], [90, 40 * n], [90, 40 * n + 20], [0, 40 * n + 20]], text, 0.9)
            for n, text in enumerate(screens[int(Path(path).stem) - 1])
        ]
        return cells, None

    return read_frames([Path(f"{n}.jpg") for n in range(1, len(screens) + 1)], engine)


def texts(screens: list[list[str]]) -> list[str]:
    return [line.text for line in read(screens)]


PAGES = [TOPICS[start : start + PAGE] for start in range(len(TOPICS) - PAGE + 1)]


def test_a_list_that_scrolls_up_keeps_each_row_one_time() -> None:
    assert texts(PAGES) == TOPICS


def test_a_list_that_scrolls_down_keeps_each_row_one_time() -> None:
    shown = texts(PAGES[::-1])
    assert sorted(shown) == sorted(TOPICS)


def test_a_list_that_scrolls_under_a_title_keeps_each_row_one_time() -> None:
    shown = texts([["Thirty tools", *page, "part one"] for page in PAGES])
    assert shown == ["Thirty tools", *TOPICS[:PAGE], "part one", *TOPICS[PAGE:]]


def test_a_row_that_changes_in_its_place_does_not_keep_the_frame_before() -> None:
    first = [*TOPICS[:9], "so today"]
    assert texts([first, [*TOPICS[:9], "we look"]]) == [*TOPICS[:9], "we look"]


def test_a_misread_row_is_no_scroll() -> None:
    first = ["Ruter", *TOPICS[1:PAGE]]
    lines = read([first, [*TOPICS[:PAGE], "Quarry"]])
    assert {line.frame for line in lines} == {2}


@pytest.mark.parametrize("text", ["C#", "C++", "$9", "5%", "5 %", "#1", "9€"])
def test_a_character_with_a_sign_stays(text: str) -> None:
    assert texts([[text]]) == [text]


@pytest.mark.parametrize("text", ["o", "+", "%", "- o", "o ."])
def test_a_bare_character_or_sign_is_dropped(text: str) -> None:
    assert texts([[text]]) == []


@pytest.mark.parametrize(
    ("first", "second"), [("C++", "C#"), ("Made in C", "Made in C#"), ("$5", "5%")]
)
def test_a_later_frame_keeps_a_row_with_another_sign(first: str, second: str) -> None:
    shown = texts([["Router", "Memory", first], ["Router", "Memory", second]])
    assert first in shown and second in shown


def dropped(text: str, speech: str) -> bool:
    transcript = Transcript(
        language="en", segments=[Segment(start_s=0, end_s=2, text=speech)]
    )
    return without_subtitles([OcrLine(frame=1, text=text, score=0.9)], transcript)[1] == 1


@pytest.mark.parametrize(
    ("text", "speech"),
    [
        ("RAG", "It needs less storage."),
        ("art", "Now start the server."),
        ("port", "The report is long."),
        ("C#", "Take vitamin C each day."),
    ],
)
def test_a_text_inside_a_spoken_word_is_no_subtitle(text: str, speech: str) -> None:
    assert not dropped(text, speech)


@pytest.mark.parametrize(
    ("text", "speech"),
    [
        ("RAG", "We use RAG here."),
        ("Usethese for", "Use these for coding."),
        ("dont stop", "So don't stop now."),
        ("only $9", "It costs only $9."),
    ],
)
def test_whole_spoken_words_are_a_subtitle(text: str, speech: str) -> None:
    assert dropped(text, speech)
