from pathlib import Path

import pytest

from gateway.fakes import FakeProvider
from gateway.shape import CutAnswer
from visuals.draw import ATTEMPTS, draw_visuals
from visuals.fakes import EVIDENCE, arrow, box, diagram

pytestmark = pytest.mark.req("RS-36")

CUT = CutAnswer(4096)
FRAMES = [Path(f"frame_{number}.jpg") for number in range(1, 4)]
TEXTS = {3: "User Goal | Gate\nModelA | Model B"}


def test_a_cut_drawing_gets_another_try() -> None:
    provider = FakeProvider([CUT, diagram().model_dump_json()])
    visuals, findings = draw_visuals(FRAMES, TEXTS, EVIDENCE, provider)
    assert [visual.drawing for visual in visuals] == [diagram()]
    assert findings == []


def test_cut_drawings_only_keep_the_screenshot() -> None:
    visuals, findings = draw_visuals(FRAMES, TEXTS, EVIDENCE, FakeProvider([CUT] * ATTEMPTS))
    assert [(visual.frame, visual.drawing) for visual in visuals] == [(3, None)]
    assert findings == ["The model gave no valid drawing of frame 3: see the screenshot"]


def test_a_cut_second_look_at_the_lines_keeps_the_chain() -> None:
    chain = diagram(
        boxes=[box("User Goal"), box("Gate"), box("Model B")],
        arrows=[arrow("User Goal", "Gate"), arrow("Gate", "Model B")],
    )
    provider = FakeProvider([chain.model_dump_json(), CUT])
    visuals, _ = draw_visuals(FRAMES, TEXTS, EVIDENCE, provider)
    assert [visual.drawing for visual in visuals] == [chain]
    assert provider.answers == []
