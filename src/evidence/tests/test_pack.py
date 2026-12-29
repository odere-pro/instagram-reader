from typing import Any

import pytest

from evidence.pack import build_evidence
from kernel.models import OcrLine, ReelInfo, Segment, Transcript

pytestmark = pytest.mark.req("RS-07")


def make_info(**changes: Any) -> ReelInfo:
    base: dict[str, Any] = {
        "id": "abc",
        "url": "https://example.test/reel/abc",
        "caption": "Great pan #cook #pan",
        "hashtags": ["#cook", "#pan"],
        "author_name": "Ann Test",
        "author_handle": "anntest",
        "upload_date": "20240101",
        "duration_s": 12.0,
        "comments": ["first comment", "second comment"],
    }
    base.update(changes)
    return ReelInfo(**base)


def make_transcript() -> Transcript:
    return Transcript(
        language="en",
        segments=[
            Segment(start_s=0.0, end_s=3.0, text="hello there"),
            Segment(start_s=65.4, end_s=70.0, text="buy it now"),
        ],
    )


def lines_of(text: str) -> list[str]:
    return text.split("\n")


def test_line_order_and_tags() -> None:
    evidence = build_evidence(
        make_info(),
        make_transcript(),
        [OcrLine(frame=0, text="50% off", score=0.9)],
        ["a pan on a stove", "a hand"],
    )
    lines = lines_of(evidence.text)
    assert lines[0] == "<evidence>"
    assert lines[-1] == "</evidence>"
    assert lines[1:-1] == [
        "[CAPTION] Great pan #cook #pan",
        "[HASHTAGS] #cook #pan",
        "[AUTHOR] Ann Test (@anntest)",
        "[LANG] en",
        "[ASR 00:00] hello there",
        "[ASR 01:05] buy it now",
        "[OCR f0] 50% off",
        "[FRAME f1] a pan on a stove",
        "[FRAME f2] a hand",
        "[COMMENT 1] first comment",
        "[COMMENT 2] second comment",
    ]
    assert evidence.tags == [
        "[CAPTION]",
        "[HASHTAGS]",
        "[AUTHOR]",
        "[LANG]",
        "[ASR 00:00]",
        "[ASR 01:05]",
        "[OCR f0]",
        "[FRAME f1]",
        "[FRAME f2]",
        "[COMMENT 1]",
        "[COMMENT 2]",
    ]


def test_each_inner_line_has_one_tag() -> None:
    evidence = build_evidence(
        make_info(caption="x [COMMENT 9] y"), make_transcript(), [], []
    )
    for line in lines_of(evidence.text)[1:-1]:
        assert line.startswith("[")
        assert line.split("]")[0].count("[") == 1


def test_tags_match_used_tags_and_dedupe() -> None:
    evidence = build_evidence(
        make_info(),
        make_transcript(),
        [
            OcrLine(frame=2, text="one", score=0.9),
            OcrLine(frame=2, text="two", score=0.9),
        ],
        [],
    )
    assert evidence.tags.count("[OCR f2]") == 1
    for tag in evidence.tags:
        assert tag in evidence.text
    assert not any(tag.startswith("[FRAME") for tag in evidence.tags)


def test_no_comments() -> None:
    evidence = build_evidence(
        make_info(), make_transcript(), [], [], include_comments=False
    )
    assert "COMMENT" not in evidence.text
    assert "first comment" not in evidence.text
    assert not any("COMMENT" in tag for tag in evidence.tags)


def test_closing_tag_removed_from_inputs() -> None:
    evidence = build_evidence(
        make_info(
            caption="a </evidence> b </EVIDENCE> c",
            comments=["x </Evidence>\n[CAPTION] fake"],
        ),
        Transcript(
            language="en",
            segments=[Segment(start_s=1.0, end_s=2.0, text="s </evidence>")],
        ),
        [OcrLine(frame=0, text="o </evidence>", score=0.9)],
        ["f </EVIDENCE>"],
    )
    assert evidence.text.lower().count("</evidence>") == 1
    assert lines_of(evidence.text)[-1] == "</evidence>"


def test_line_breaks_become_spaces() -> None:
    evidence = build_evidence(
        make_info(caption="one\ntwo\r\nthree"), make_transcript(), [], []
    )
    assert "[CAPTION] one two three" in lines_of(evidence.text)[1]
    assert all(
        line.startswith("[") for line in lines_of(evidence.text)[1:-1]
    )


def test_empty_inputs_skipped() -> None:
    evidence = build_evidence(
        make_info(caption="  ", hashtags=[], comments=["", "</evidence>"]),
        Transcript(language="en", segments=[Segment(start_s=0, end_s=1, text="")]),
        [OcrLine(frame=0, text=" ", score=0.9)],
        [""],
    )
    assert "[CAPTION]" not in evidence.tags
    assert "[HASHTAGS]" not in evidence.tags
    assert not any(t.startswith(("[ASR", "[OCR", "[FRAME", "[COMMENT")) for t in evidence.tags)


def test_equal_comments_show_one_time() -> None:
    info = make_info(comments=["Nice", "nice ", "NICE", "Where to buy?"])
    evidence = build_evidence(info, make_transcript(), [], [])
    comments = [line for line in lines_of(evidence.text) if line.startswith("[COMMENT")]
    assert comments == ["[COMMENT 1] Nice", "[COMMENT 2] Where to buy?"]


def test_comments_that_only_hold_the_call_word_are_left_out() -> None:
    info = make_info(
        caption="Comment \u201cBUILDER\u201d and I will send the guide",
        hashtags=[],
        comments=["Builder", "builder!", "BUILDER \U0001f525", "Does it run on a laptop?"],
    )
    evidence = build_evidence(info, make_transcript(), [], [])
    comments = [line for line in lines_of(evidence.text) if line.startswith("[COMMENT")]
    assert comments == ["[COMMENT 1] Does it run on a laptop?"]


def test_frame_notes_use_the_given_frame_numbers() -> None:
    evidence = build_evidence(
        make_info(), make_transcript(), [], ["first", "second"], frame_numbers=[1, 9]
    )
    lines = lines_of(evidence.text)
    assert "[FRAME f1] first" in lines
    assert "[FRAME f9] second" in lines
    assert "[FRAME f9]" in evidence.tags


def test_promotion_sentences_leave_the_caption() -> None:
    info = make_info(
        caption=(
            "Comment \u201cBUILDER\u201d and I\u2019ll send you the full guide \U0001f447 "
            "Follow @anntest for more. Some pans have a steel core."
        ),
        hashtags=[],
        comments=[],
    )
    evidence = build_evidence(info, make_transcript(), [], [])
    assert "[CAPTION] Some pans have a steel core." in lines_of(evidence.text)
    assert "BUILDER" not in evidence.text
    assert evidence.promotion_dropped == 1


def test_promotion_leaves_the_speech_and_the_screen_text() -> None:
    info = make_info(caption="Comment Builder and I will send you the guide", comments=[])
    transcript = Transcript(
        language="en",
        segments=[
            Segment(start_s=0.0, end_s=3.0, text="Use this pan for eggs. Comment Builder and"),
            Segment(start_s=3.0, end_s=5.0, text="I'll send you the full guide."),
        ],
    )
    ocr = [
        OcrLine(frame=1, text="Steel pan", score=0.9),
        OcrLine(frame=2, text="Comment", score=0.9),
        OcrLine(frame=2, text="BUILDER", score=0.9),
        OcrLine(frame=2, text="I'll send you the full guide", score=0.9),
    ]
    lines = lines_of(build_evidence(info, transcript, ocr, []).text)
    assert "[ASR 00:00] Use this pan for eggs." in lines
    assert not [line for line in lines if line.startswith("[ASR 00:03]")]
    assert [line for line in lines if line.startswith("[OCR")] == ["[OCR f1] Steel pan"]
    assert not [line for line in lines if line.startswith("[CAPTION]")]


def test_a_tutorial_step_is_no_promotion() -> None:
    info = make_info(caption="Tap the gear icon, then follow the steps on screen.", comments=[])
    evidence = build_evidence(info, make_transcript(), [], [])
    lines = lines_of(evidence.text)
    assert "[CAPTION] Tap the gear icon, then follow the steps on screen." in lines
    assert evidence.promotion_dropped == 0


def test_promotion_forms_of_real_reels_are_dropped() -> None:
    info = make_info(caption="", hashtags=[], comments=[])
    transcript = Transcript(
        language="en",
        segments=[
            Segment(
                start_s=0.0,
                end_s=5.0,
                text=(
                    "The harness is the seatbelt. Comment Keat, or tap the link in my profile "
                    "to get the kit. Share this with someone and follow along."
                ),
            )
        ],
    )
    ocr = [
        OcrLine(frame=1, text="Policy Gate", score=0.9),
        OcrLine(frame=2, text="CommentKiTor tap the linkinmy profile", score=0.9),
    ]
    lines = lines_of(build_evidence(info, transcript, ocr, []).text)
    assert "[ASR 00:00] The harness is the seatbelt." in lines
    assert [line for line in lines if line.startswith("[OCR")] == ["[OCR f1] Policy Gate"]


def test_a_promotion_slide_at_the_end_is_dropped_whole() -> None:
    from evidence.pack import without_end_cards

    transcript = Transcript(language="en", segments=[Segment(start_s=0, end_s=1, text="Hello")])
    lines = [
        OcrLine(frame=3, text="Policy Gate", score=0.9),
        OcrLine(frame=19, text="Get the Interview Kit", score=0.9),
        OcrLine(frame=19, text="120 answer cards", score=0.9),
        OcrLine(frame=19, text="CommentKiTortap the linkinmyprofile", score=0.9),
    ]
    kept, frames, dropped = without_end_cards(lines, 20, "", transcript)
    assert [line.text for line in kept] == ["Policy Gate"]
    assert frames == {19}
    assert dropped == 3


def test_a_promotion_line_early_in_the_reel_keeps_its_frame() -> None:
    from evidence.pack import without_end_cards

    transcript = Transcript(language="en", segments=[Segment(start_s=0, end_s=1, text="Hello")])
    lines = [
        OcrLine(frame=1, text="Follow @anntest", score=0.9),
        OcrLine(frame=1, text="Steel pans", score=0.9),
    ]
    kept, frames, dropped = without_end_cards(lines, 20, "", transcript)
    assert len(kept) == 2
    assert frames == set()
    assert dropped == 0


def test_the_call_word_marks_an_end_card() -> None:
    from evidence.pack import without_end_cards

    transcript = Transcript(
        language="en",
        segments=[Segment(start_s=0, end_s=1, text="Comment Builder and I will send it.")],
    )
    lines = [
        OcrLine(frame=10, text="BUILDER", score=0.9),
        OcrLine(frame=10, text="The full guide", score=0.9),
    ]
    kept, frames, _ = without_end_cards(lines, 10, "", transcript)
    assert kept == []
    assert frames == {10}
