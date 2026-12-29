from pathlib import Path

import pytest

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


def test_the_real_engine_is_built_one_time(monkeypatch) -> None:
    import sys
    import types

    from ocr import read as module

    made: list[int] = []

    class CountingEngine:
        def __init__(self) -> None:
            made.append(1)

    fake = types.ModuleType("rapidocr_onnxruntime")
    fake.__dict__.update(RapidOCR=CountingEngine)
    monkeypatch.setitem(sys.modules, "rapidocr_onnxruntime", fake)
    module.default_engine.cache_clear()
    try:
        assert module.default_engine() is module.default_engine()
        assert made == [1]
    finally:
        module.default_engine.cache_clear()


class EngineFault(Exception):
    pass


def test_an_engine_error_becomes_an_ocr_failure() -> None:
    from ocr.read import OcrFailed, guarded

    def broken(path: str):
        raise EngineFault("bad graph")

    run = guarded(broken, lambda: (EngineFault,))
    with pytest.raises(OcrFailed) as caught:
        read_frames([Path("f1.jpg")], run)
    assert isinstance(caught.value, RuntimeError)
    assert str(caught.value) == "The text reader failed: EngineFault"
    assert isinstance(caught.value.__cause__, EngineFault)


def test_a_guarded_engine_gives_the_result_of_the_engine() -> None:
    from ocr.read import guarded

    engine = fake_engine({"f1.jpg": [(BOX, "Hello", 0.9)]})
    lines = read_frames([Path("f1.jpg")], guarded(engine, lambda: (EngineFault,)))
    assert [line.text for line in lines] == ["Hello"]


def test_the_engine_errors_are_the_error_classes_of_the_engine_module(monkeypatch) -> None:
    import sys
    import types

    from ocr.read import ENGINE_MODULES, engine_errors

    fake = types.ModuleType("engine")
    fake.__dict__.update(Fail=EngineFault, version="1", Session=object)
    for name in ENGINE_MODULES:
        monkeypatch.setitem(sys.modules, name, fake)
    assert set(engine_errors()) == {EngineFault}


def test_the_errors_that_the_real_engine_raises_itself_are_known() -> None:
    from rapidocr_onnxruntime.utils.infer_engine import ONNXRuntimeError
    from rapidocr_onnxruntime.utils.load_image import LoadImageError

    from ocr.read import engine_errors

    assert {ONNXRuntimeError, LoadImageError} <= set(engine_errors())


NEAR_ROWS = [
    ["iPhone 16 Pro", "iPhone 17 Pro"],
    ["Orbix 5.1 mini", "Orbix 5.2 mini"],
    ["Plan A costs a little", "Plan B costs a little"],
    ["Starter plan", "Startup plan"],
    ["temperature = 0.1", "temperature = 0.7"],
]


@pytest.mark.parametrize("texts", NEAR_ROWS)
def test_near_rows_of_one_frame_all_stay(texts: list[str]) -> None:
    engine = fake_engine({"a.jpg": [(BOX, text, 0.9) for text in texts]})
    assert [line.text for line in read_frames(frames("a.jpg"), engine)] == texts


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("Orbix 5.1 mini", "Orbix 5.2 mini"),
        ("Worker group A", "Worker group B"),
        ("1.5 GB", "15 GB"),
    ],
)
def test_a_later_frame_keeps_a_row_with_another_number_or_letter(first: str, second: str) -> None:
    same = [(BOX, "Router", 0.9), (BOX, "Memory", 0.9)]
    engine = fake_engine(
        {
            "a.jpg": [*same, (BOX, first, 0.9)],
            "b.jpg": [*same, (BOX, second, 0.9)],
        }
    )
    texts = [line.text for line in read_frames(frames("a.jpg", "b.jpg"), engine)]
    assert first in texts and second in texts


SLIDE = ["Router picks", "Worker writes", "Critic checks", "Memory keeps", "Planner splits"]
FOOTER = "Follow me for more"


@pytest.mark.req("RS-07")
def test_a_footer_on_the_last_frames_does_not_take_the_slide_with_it() -> None:
    from evidence.pack import card_test, without_end_cards
    from kernel.models import Transcript

    silent = Transcript(language="en", segments=[])
    names = [f"{n}.jpg" for n in range(1, 21)]
    shown: dict[str, list | None] = {
        name: [(BOX, text, 0.9) for text in (SLIDE + [FOOTER] * (n > 17))]
        for n, name in enumerate(names, 1)
    }
    lines = read_frames(frames(*names), fake_engine(shown), is_card=card_test("", silent))
    kept, cards, _ = without_end_cards(lines, 20, "", silent)
    assert [line.text for line in kept] == SLIDE
    assert cards == {18}


def test_a_card_that_builds_up_at_the_end_gives_one_frame() -> None:
    engine = fake_engine(
        {
            **{f"{n}.jpg": [(BOX, "Router", 0.9)] for n in range(1, 9)},
            "9.jpg": [(BOX, "Get the kit", 0.9)],
            "10.jpg": [(BOX, "Get the kit", 0.9), (BOX, FOOTER, 0.9)],
        }
    )
    names = [f"{n}.jpg" for n in range(1, 11)]
    lines = read_frames(frames(*names), engine, is_card=lambda text: text == FOOTER)
    assert [(line.frame, line.text) for line in lines] == [
        (1, "Router"),
        (10, "Get the kit"),
        (10, FOOTER),
    ]
