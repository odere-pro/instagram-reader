from pathlib import Path
from typing import Any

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


def read(screens: list[list[str]], **options: Any) -> list[OcrLine]:
    def engine(path: str):
        cells = [
            ([[0, 40 * n], [90, 40 * n], [90, 40 * n + 20], [0, 40 * n + 20]], text, 0.9)
            for n, text in enumerate(screens[int(Path(path).stem) - 1])
        ]
        return cells, None

    return read_frames([Path(f"{n}.jpg") for n in range(1, len(screens) + 1)], engine, **options)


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


FIXED = ["Weekly report", "Overview"]


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("US market share", "UK market share"),
        ("Needs labels", "Needs no labels"),
        ("Agents with tools", "Agents without tools"),
        ("Do use this in production", "Do not use this in production"),
        ("Secure mode", "Insecure mode"),
        ("Supervised learning", "Unsupervised learning"),
    ],
)
def test_a_later_text_with_another_word_stays(first: str, second: str) -> None:
    for one, other in ((first, second), (second, first)):
        assert texts([[*FIXED, one], [*FIXED, other]]) == [*FIXED, one, other]


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("Growth +5%", "Growth -5%"),
        ("Growth 5%", "Growth -5%"),
        ("Growth 5%", "Growth \u22125%"),
        ("Latency < 5 ms", "Latency > 5 ms"),
        ("Score \u2264 5", "Score \u2265 5"),
    ],
)
def test_a_later_text_with_another_leading_sign_stays(first: str, second: str) -> None:
    assert texts([[*FIXED, first], [*FIXED, second]]) == [*FIXED, first, second]


@pytest.mark.parametrize(
    ("first", "misread"),
    [
        ("Policy Gate", "Polic Gate"),
        ("Policy Gate", "PolicyGate"),
        ("Context Builder", "ContextBuiIder"),
        ("Growth \u22125%", "Growth -5%"),
        ("3-5 days", "3 - 5 days"),
    ],
)
def test_a_misread_text_is_still_a_repeat(first: str, misread: str) -> None:
    assert texts([[*FIXED, first], [*FIXED, misread]]) == [*FIXED, first]


@pytest.mark.parametrize("text", ["$ 9", "# 1", "\u20ac 5", "+5", "-5", "<5"])
def test_a_character_after_a_sign_stays(text: str) -> None:
    assert texts([[text]]) == [text]


ITEMS = [
    "Quarry", "Tunnel", "Orchid", "Glacier", "Pepper",
    "Magnet", "Violin", "Saddle", "Kernel", "Walnut",
]


@pytest.mark.parametrize(
    ("top", "bottom", "page"),
    [
        (["Models", "Search tools"], ["Home", "Settings"], 4),
        (["Models", "Search tools"], [], 3),
        (["Models"], ["Home", "Settings", "Profile", "Inbox"], 5),
    ],
)
def test_a_list_that_scrolls_between_fixed_rows_keeps_each_row(
    top: list[str], bottom: list[str], page: int
) -> None:
    starts = range(len(ITEMS) - page + 1)
    screens = [[*top, *ITEMS[start : start + page], *bottom] for start in starts]
    for order in (screens, screens[::-1]):
        assert sorted(texts(order)) == sorted([*top, *ITEMS, *bottom])


@pytest.mark.parametrize(
    ("text", "speech"),
    [
        ("1.5 GB", "You need 15 GB of memory."),
        ("$1.50", "It costs $150 today."),
        ("-5%", "Sales grew 5% this year."),
        ("3-5 days", "It takes 35 days."),
        ("Orbix 3.5", "We run Orbix 35 here."),
    ],
)
def test_a_text_with_another_number_than_the_speech_is_no_subtitle(
    text: str, speech: str
) -> None:
    assert not dropped(text, speech)


@pytest.mark.parametrize(
    ("text", "speech"),
    [
        ("1.5 GB", "You need 1.5 GB of memory."),
        ("version 3.", "This is version 3."),
        ("a well-known tool", "It is a well known tool."),
        ("1,000 users", "We have 1,000 users now."),
    ],
)
def test_a_spoken_text_with_the_same_number_is_a_subtitle(text: str, speech: str) -> None:
    assert dropped(text, speech)


@pytest.mark.parametrize("size", [1, 2, 3, 4])
def test_a_slide_near_the_end_stays_when_the_next_frame_adds_a_call(size: int) -> None:
    slide = ["Orbix costs 9 dollars", "It runs offline", "It needs 8 GB", "It speaks Swedish"]
    topics = [[f"Topic {word}", f"Point about {word}"] for word in TOPICS[:6]]
    screens = [*topics, slide[:size], [*slide[:size], "Follow me for more"]]
    lines = read(screens, is_card=lambda text: text.startswith("Follow"))
    assert [line.text for line in lines if line.frame == 7] == slide[:size]


def test_a_short_total_near_the_end_stays_when_the_next_frame_adds_a_call() -> None:
    topics = [[f"Topic {word}", f"Point about {word}"] for word in TOPICS[:6]]
    screens = [*topics, ["Total: $49"], ["Total: $49", "Follow me for more"]]
    lines = read(screens, is_card=lambda text: text.startswith("Follow"))
    assert [line.text for line in lines if line.frame == 7] == ["Total: $49"]
