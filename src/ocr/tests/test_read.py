from pathlib import Path

import pytest

from kernel.models import OcrLine
from ocr.read import read_frames

pytestmark = pytest.mark.req("RS-06")

BOX = [[0, 0], [1, 0], [1, 1], [0, 1]]


def box(left: int, top: int, width: int = 100, height: int = 20) -> list[list[int]]:
    right, bottom = left + width, top + height
    return [[left, top], [right, top], [right, bottom], [left, bottom]]


def stacked(items):
    if items is None:
        return None
    return [
        (box(0, 40 * row) if cell_box is BOX else cell_box, text, score)
        for row, (cell_box, text, score) in enumerate(items)
    ]


def fake_engine(results: dict[str, list[tuple[list[list[int]], str, float]] | None]):
    def engine(path: str):
        return stacked(results[Path(path).name]), None

    return engine


def frames(*names: str) -> list[Path]:
    return [Path(name) for name in names]


def test_keeps_only_scores_above_threshold() -> None:
    engine = fake_engine(
        {"a.jpg": [(BOX, "keep", 0.61), (BOX, "edge", 0.6), (BOX, "low", 0.2)]}
    )
    assert read_frames(frames("a.jpg"), engine) == [
        OcrLine(frame=1, text="keep", score=0.61)
    ]


def test_drops_a_frame_that_repeats_the_frame_before_it() -> None:
    engine = fake_engine(
        {
            "a.jpg": [(BOX, "Buy  Now", 0.9), (BOX, "Lamp", 0.9)],
            "b.jpg": [(BOX, "lamp", 0.9), (BOX, "  buy now ", 0.95)],
            "c.jpg": [(BOX, "New text", 0.9)],
        }
    )
    result = read_frames(frames("a.jpg", "b.jpg", "c.jpg"), engine)
    assert [(line.frame, line.text) for line in result] == [
        (1, "Buy  Now"),
        (1, "Lamp"),
        (3, "New text"),
    ]


def test_keeps_a_text_of_an_earlier_frame_in_a_new_group() -> None:
    engine = fake_engine(
        {
            "a.jpg": [(BOX, "Coding", 0.9), (BOX, "Model A", 0.9)],
            "b.jpg": [(BOX, "Vision", 0.9), (BOX, "Model A", 0.9)],
        }
    )
    result = read_frames(frames("a.jpg", "b.jpg"), engine)
    assert [(line.frame, line.text) for line in result] == [
        (1, "Coding"),
        (1, "Model A"),
        (2, "Vision"),
        (2, "Model A"),
    ]


def test_a_header_on_most_frames_shows_one_time() -> None:
    engine = fake_engine(
        {
            "a.jpg": [(BOX, "Open Models", 0.9), (BOX, "Coding", 0.9)],
            "b.jpg": [(BOX, "Open Models", 0.9), (BOX, "Chat", 0.9)],
            "c.jpg": [(BOX, "OpenModels", 0.9), (BOX, "Vision", 0.9)],
            "d.jpg": [(BOX, "Open Models", 0.9), (BOX, "Video", 0.9)],
            "e.jpg": [(BOX, "Speech", 0.9)],
        }
    )
    names = frames("a.jpg", "b.jpg", "c.jpg", "d.jpg", "e.jpg")
    texts = [line.text for line in read_frames(names, engine)]
    assert texts == ["Open Models", "Coding", "Chat", "Vision", "Video", "Speech"]


def test_drops_repeat_inside_same_frame() -> None:
    engine = fake_engine({"a.jpg": [(BOX, "Hi", 0.9), (BOX, "hi", 0.9)]})
    assert len(read_frames(frames("a.jpg"), engine)) == 1


def test_frame_number_is_one_based_position() -> None:
    engine = fake_engine(
        {"a.jpg": None, "b.jpg": [(BOX, "xx", 0.9)], "c.jpg": [(BOX, "yy", 0.9)]}
    )
    result = read_frames(frames("a.jpg", "b.jpg", "c.jpg"), engine)
    assert [(line.frame, line.text) for line in result] == [(2, "xx"), (3, "yy")]


def test_none_result_gives_no_lines() -> None:
    assert read_frames(frames("a.jpg"), fake_engine({"a.jpg": None})) == []


def test_texts_on_one_row_join_from_left_to_right() -> None:
    engine = fake_engine(
        {
            "a.jpg": [
                (box(300, 102), "Apache 2.0", 0.8),
                (box(0, 100), "Pelu Editor", 0.9),
                (box(150, 98), "35 GB", 0.95),
            ]
        }
    )
    assert read_frames(frames("a.jpg"), engine) == [
        OcrLine(frame=1, text="Pelu Editor | 35 GB | Apache 2.0", score=0.8)
    ]


def test_rows_go_from_top_to_bottom() -> None:
    engine = fake_engine(
        {
            "a.jpg": [
                (box(0, 200), "Row two", 0.9),
                (box(150, 200), "B", 0.9),
                (box(0, 100), "Row one", 0.9),
                (box(150, 100), "A", 0.9),
            ]
        }
    )
    texts = [line.text for line in read_frames(frames("a.jpg"), engine)]
    assert texts == ["Row one | A", "Row two | B"]


def test_a_text_half_a_line_lower_starts_a_new_row() -> None:
    engine = fake_engine(
        {"a.jpg": [(box(0, 100), "Title", 0.9), (box(150, 112), "Sub", 0.9)]}
    )
    assert [line.text for line in read_frames(frames("a.jpg"), engine)] == ["Title", "Sub"]


def test_a_low_score_text_stays_out_of_its_row() -> None:
    engine = fake_engine(
        {"a.jpg": [(box(0, 100), "Keep", 0.9), (box(150, 100), "noise", 0.3)]}
    )
    assert [line.text for line in read_frames(frames("a.jpg"), engine)] == ["Keep"]


def test_a_frame_that_the_next_frame_covers_is_dropped() -> None:
    engine = fake_engine(
        {
            "a.jpg": [(BOX, "Goal", 0.9)],
            "b.jpg": [(BOX, "Goal", 0.9), (BOX, "Context Builder", 0.9)],
            "c.jpg": [(BOX, "Goal", 0.9), (BOX, "ContextBuilder", 0.9), (BOX, "LLM", 0.9)],
            "d.jpg": [(BOX, "Get the kit", 0.9)],
        }
    )
    result = read_frames(frames("a.jpg", "b.jpg", "c.jpg", "d.jpg"), engine)
    assert [(line.frame, line.text) for line in result] == [
        (3, "Goal"),
        (3, "ContextBuilder"),
        (3, "LLM"),
        (4, "Get the kit"),
    ]


def test_a_frame_with_a_fifth_of_new_text_or_less_is_covered() -> None:
    first = [(BOX, f"line {n}", 0.9) for n in range(5)]
    second = [(BOX, f"line {n}", 0.9) for n in range(4)] + [(BOX, "new", 0.9)]
    engine = fake_engine({"a.jpg": first, "b.jpg": second})
    assert {line.frame for line in read_frames(frames("a.jpg", "b.jpg"), engine)} == {2}


def test_a_text_of_one_character_is_dropped() -> None:
    engine = fake_engine({"a.jpg": [(BOX, "o", 0.9), (BOX, "Q4", 0.9), (BOX, " . ", 0.9)]})
    assert [line.text for line in read_frames(frames("a.jpg"), engine)] == ["Q4"]


def test_subtitle_frames_are_dropped_and_counted() -> None:
    from kernel.models import Segment, Transcript
    from ocr.read import without_subtitles

    transcript = Transcript(
        language="en",
        segments=[Segment(start_s=0, end_s=2, text="Use these for coding, at home.")],
    )
    lines = [
        OcrLine(frame=1, text="Coding", score=0.9),
        OcrLine(frame=1, text="Pelu Editor", score=0.9),
        OcrLine(frame=2, text="home,", score=0.9),
        OcrLine(frame=3, text="Use these", score=0.9),
        OcrLine(frame=3, text="for coding", score=0.9),
        OcrLine(frame=4, text="Qwen 4", score=0.9),
    ]
    kept, dropped = without_subtitles(lines, transcript)
    assert [(line.frame, line.text) for line in kept] == [
        (1, "Coding"),
        (1, "Pelu Editor"),
        (4, "Qwen 4"),
    ]
    assert dropped == 3


def test_a_scene_shows_each_text_one_time() -> None:
    engine = fake_engine(
        {
            "a.jpg": [
                (BOX, "User Goal", 0.9),
                (BOX, "Policy Gate", 0.9),
                (BOX, "DELETE all records", 0.9),
            ],
            "b.jpg": [
                (BOX, "UserGoal", 0.9),
                (BOX, "Polic Gate", 0.9),
                (BOX, "BLOCKED", 0.9),
                (BOX, "Constraints", 0.9),
            ],
            "c.jpg": [
                (BOX, "User Goal", 0.9),
                (BOX, "Policy Gate", 0.9),
                (BOX, "Constraints", 0.9),
                (BOX, "Tools", 0.9),
                (BOX, "Verify", 0.9),
            ],
            "d.jpg": [(BOX, "Get the kit", 0.9)],
            "e.jpg": [(BOX, "Save it for later", 0.9)],
        }
    )
    result = read_frames(frames("a.jpg", "b.jpg", "c.jpg", "d.jpg", "e.jpg"), engine)
    assert [(line.frame, line.text) for line in result] == [
        (1, "User Goal"),
        (1, "Policy Gate"),
        (1, "DELETE all records"),
        (2, "BLOCKED"),
        (2, "Constraints"),
        (3, "Tools"),
        (3, "Verify"),
        (4, "Get the kit"),
        (5, "Save it for later"),
    ]


def test_a_new_scene_shows_a_text_again() -> None:
    engine = fake_engine(
        {
            "a.jpg": [(BOX, "Cybersecurity", 0.9), (BOX, "Model A", 0.9), (BOX, "Model B", 0.9)],
            "b.jpg": [(BOX, "Uncensored", 0.9), (BOX, "Model A", 0.9), (BOX, "Model C", 0.9)],
        }
    )
    texts = [line.text for line in read_frames(frames("a.jpg", "b.jpg"), engine)]
    assert texts == ["Cybersecurity", "Model A", "Model B", "Uncensored", "Model A", "Model C"]
