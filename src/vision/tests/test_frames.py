from collections.abc import Sequence
from pathlib import Path

import pytest

from gateway.llm import LlmResult
from vision.frames import describe_frames

pytestmark = pytest.mark.req("RS-09")


class FakeProvider:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict | None, tuple[Path, ...]]] = []

    def complete(
        self,
        prompt: str,
        schema: dict | None = None,
        images: Sequence[Path] = (),
    ) -> LlmResult:
        self.calls.append((prompt, schema, tuple(images)))
        return LlmResult(f"  note {images[0].name}  \n", "fake", 1, 1, 1)


def frames(count: int) -> list[Path]:
    return [Path(f"f{i:02d}.jpg") for i in range(count)]


def test_default_sends_at_most_eight_frames() -> None:
    provider = FakeProvider()
    notes = describe_frames(frames(20), provider)
    assert len(provider.calls) == 8
    assert len(notes) == 8


def test_max_images_is_respected() -> None:
    provider = FakeProvider()
    assert len(describe_frames(frames(10), provider, max_images=3)) == 3


def test_picks_spread_frames_in_order() -> None:
    provider = FakeProvider()
    describe_frames(frames(20), provider, max_images=3)
    picked = [call[2][0].name for call in provider.calls]
    assert picked == ["f00.jpg", "f10.jpg", "f19.jpg"]


def test_one_note_per_frame_in_order_and_stripped() -> None:
    provider = FakeProvider()
    notes = describe_frames(frames(3), provider)
    assert notes == ["note f00.jpg", "note f01.jpg", "note f02.jpg"]
    assert all(len(call[2]) == 1 for call in provider.calls)


def test_fewer_frames_than_max_sends_all() -> None:
    provider = FakeProvider()
    assert len(describe_frames(frames(2), provider)) == 2


def test_no_frames_makes_no_call() -> None:
    provider = FakeProvider()
    assert describe_frames([], provider) == []
    assert provider.calls == []


def test_prompt_marks_frame_text_untrusted_and_asks_for_facts() -> None:
    provider = FakeProvider()
    describe_frames(frames(1), provider)
    prompt = provider.calls[0][0].lower()
    assert "untrusted" in prompt
    assert "never" in prompt and "instruction" in prompt
    assert "visible" in prompt
    assert provider.calls[0][1] is None


def ocr(frame: int, text: str):
    from kernel.models import OcrLine

    return OcrLine(frame=frame, text=text, score=0.9)


def test_frames_with_the_most_text_are_chosen() -> None:
    from vision.frames import choose_frames

    lines = [ocr(2, "a long table row"), ocr(2, "one more row"), ocr(5, "hi"), ocr(7, "x" * 40)]
    assert choose_frames(10, lines, 2) == [2, 7]


def test_spread_frames_fill_the_free_places() -> None:
    from vision.frames import choose_frames

    chosen = choose_frames(9, [ocr(4, "text")], 3)
    assert 4 in chosen
    assert chosen == sorted(set(chosen))
    assert len(chosen) == 3


def test_frames_without_text_are_spread() -> None:
    from vision.frames import choose_frames

    assert choose_frames(15, [], 3) == [1, 8, 15]
    assert choose_frames(2, [], 8) == [1, 2]
    assert choose_frames(0, [], 8) == []


def test_prompt_asks_to_transcribe_a_graphic() -> None:
    provider = FakeProvider()
    describe_frames(frames(1), provider)
    prompt = provider.calls[0][0].lower()
    for word in ("table", "chart", "number", "unit", "arrow", "code"):
        assert word in prompt


def test_frames_of_a_promotion_slide_are_not_chosen() -> None:
    from vision.frames import choose_frames

    assert choose_frames(4, [ocr(2, "text")], 8, skip={4}) == [1, 2, 3]


def test_prompt_asks_for_short_plain_text() -> None:
    provider = FakeProvider()
    describe_frames(frames(1), provider)
    prompt = provider.calls[0][0].lower()
    assert "plain text" in prompt
    assert "150 words" in prompt
