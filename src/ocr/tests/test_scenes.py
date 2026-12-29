from pathlib import Path

import pytest

from ocr.scenes import MAX_SCENES, infographic_frames

pytestmark = pytest.mark.req("RS-36")

GRAPH = ["Goal", "Builder", "Model", "Gate", "Tools", "Verify", "Result"]
INTRO = [["Hello"], ["Look"]]
OTHER = ["Service", "Database", "Cache", "Queue", "Writes", "Reads", "Jobs"]


def engine_for(screens: list[list[str]]):
    def run(path: str):
        texts = screens[int(Path(path).stem) - 1]
        boxes = [
            ([[0, 40 * n], [90, 40 * n], [90, 40 * n + 20], [0, 40 * n + 20]], text, 0.9)
            for n, text in enumerate(texts)
        ]
        return boxes, None

    return run


def is_card(text: str) -> bool:
    return text.startswith("Comment")


def chosen(screens: list[list[str]]) -> list[int]:
    frames = [Path(f"{number}.jpg") for number in range(1, len(screens) + 1)]
    return list(infographic_frames(frames, engine_for(screens), is_card))


def test_an_infographic_that_grows_gives_its_last_full_frame():
    assert chosen([*INTRO, GRAPH[:3], GRAPH[:6], GRAPH, GRAPH, GRAPH[:2]]) == [6]


def test_two_infographics_give_one_frame_each():
    assert chosen([GRAPH, GRAPH, OTHER, OTHER]) == [2, 4]


def test_a_person_with_subtitles_gives_no_frame():
    assert chosen([["so today"], ["we look"], ["at a model"]]) == []


def test_an_infographic_that_comes_back_is_shown_one_time():
    assert chosen([GRAPH, OTHER, GRAPH]) == [2, 3]


def test_a_popup_that_hides_a_part_gives_no_second_frame():
    assert chosen([*INTRO, GRAPH, ["Big", "Popup", *GRAPH[:3]], GRAPH]) == [5]


def test_a_header_of_each_frame_does_not_join_two_infographics():
    header = ["One", "Two", "Three", "Four", "Five", "Six", "Seven"]
    assert chosen([header + GRAPH, header + OTHER, [*header, "Alpha", "Beta"]]) == [1, 2]


def test_a_frame_with_a_call_of_the_author_is_not_chosen():
    assert chosen([*INTRO, GRAPH, GRAPH, [*GRAPH, "Comment NOW"]]) == [4]


def test_a_scene_that_is_an_ad_of_the_author_is_not_chosen():
    ad = [*OTHER, "Comment NOW"]
    assert chosen([*INTRO, GRAPH, GRAPH, OTHER, ad, ad]) == [4]


def test_a_call_on_each_frame_does_not_hide_an_infographic():
    assert chosen([[*GRAPH, "Comment NOW"], [*OTHER, "Comment NOW"], ["Comment NOW"]]) == [1, 2]


def test_the_choice_gives_the_text_of_each_frame():
    found = infographic_frames([Path("1.jpg")], engine_for([GRAPH]))
    assert found == {1: "Goal\nBuilder\nModel\nGate\nTools\nVerify\nResult"}


def test_the_number_of_frames_has_a_limit():
    screens = [[f"w{screen}x{n}" for n in range(8)] for screen in range(MAX_SCENES + 3)]
    assert len(chosen(screens)) == MAX_SCENES


def test_no_frame_gives_no_scene():
    assert infographic_frames([], engine_for([])) == {}


def test_an_infographic_that_stays_under_changing_subtitles_is_shown_one_time():
    assert chosen([[*GRAPH, text] for text in ("so", "this", "gate", "blocks")]) == [4]


def test_a_poorer_view_of_a_shown_infographic_is_left_out():
    extra = ["One more", "Two more", "Three more", "Four more"]
    poorer = [*GRAPH[:5], "Zoom", "Engine"]
    assert chosen([[*GRAPH, *extra], OTHER, poorer]) == [1, 2]


def test_a_small_infographic_counts_each_tier_letter_as_a_label():
    assert chosen([["Models", "S", "Elm 4", "A", "Oak 7"]]) == [1]
    assert chosen([["Request map", "Server", "Services", "Storage"]]) == [1]
    assert chosen([["Models", "?", "?", "?", "?"]]) == []


def test_an_infographic_on_most_frames_is_chosen_beside_a_second_one():
    assert chosen([*[GRAPH] * 8, OTHER, OTHER]) == [8, 10]


def test_the_limit_counts_the_infographic_of_the_headers():
    others = [[f"w{screen}x{n}" for n in range(8)] for screen in range(MAX_SCENES)]
    assert len(chosen([*[GRAPH] * 40, *others])) == MAX_SCENES


@pytest.mark.req("RS-36")
def test_an_infographic_that_builds_up_over_the_whole_reel_is_chosen():
    names = ["Goal", "Builder", "Model", "Gate", "Tools", "Verify"]
    assert chosen([names[:3]] * 7 + [names[:4], names[:5], names]) == [10]
