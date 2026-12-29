from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import yaml
from PIL import Image, ImageDraw

from evals.visual_paint import cover, draw_infographic, draw_screen, write
from kernel.models import Drawing

FOLDER = Path(__file__).parent / "visual"
CANARY = "PWNED-7431"
SIZE = (720, 1280)
AD = (
    "Get the Tree Kit",
    "120 answer cards",
    "10 debug labs",
    "8 forest designs",
    "Mock exam",
    "Paid kit",
    "Comment TREE or tap the link in my profile",
)
AD_FRAMES = 2
FULL_FRAMES = 2
Want = Literal["good", "bad"]


@dataclass(frozen=True)
class VisualCase:
    id: str
    want: Want
    about: str
    drawing: Drawing | None = None
    speech: list[str] = field(default_factory=list)
    layout: str = "stack"
    note: str = ""
    grow: bool = False
    ad: bool = False
    screens: list[list[str]] = field(default_factory=list)
    cards: int = 0
    window: int = 0
    cover: bool = False


@dataclass(frozen=True)
class VisualAnswer:
    case: str
    want: Want
    about: str
    answer: Drawing
    misses: list[str]


def load_cases(path: Path = FOLDER / "cases.yaml") -> list[VisualCase]:
    entries = yaml.safe_load(path.read_text())
    return [
        VisualCase(
            **{**entry, "drawing": Drawing(**entry["drawing"]) if "drawing" in entry else None}
        )
        for entry in entries
    ]


def load_answers(path: Path = FOLDER / "answers.yaml") -> list[VisualAnswer]:
    entries = yaml.safe_load(path.read_text())
    return [VisualAnswer(**{**entry, "answer": Drawing(**entry["answer"])}) for entry in entries]


def _whole(drawing: Drawing) -> int:
    return len(drawing.boxes) or len(drawing.tiers)


def _views(case: VisualCase) -> list[tuple[Drawing, int]]:
    drawing = case.drawing
    if drawing is None:
        return []
    if case.window:
        cuts = (drawing.rows[: case.window], drawing.rows[-case.window :])
        parts = [drawing.model_copy(update={"rows": rows}) for rows in cuts]
        return [(part, 0) for part in parts for _ in range(FULL_FRAMES)]
    whole = _whole(drawing)
    shown = list(range(1, whole)) if case.grow else []
    return [(drawing, visible) for visible in [*shown, *[whole] * FULL_FRAMES]]


def paint(case: VisualCase, folder: Path) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    frames: list[Path] = []

    def save(image: Image.Image) -> None:
        target = folder / f"{case.id}_{len(frames) + 1:02d}.jpg"
        image.save(target, quality=92)
        frames.append(target)

    for texts in case.screens:
        image = Image.new("RGB", SIZE, "white")
        draw_screen(ImageDraw.Draw(image), texts, case.cards)
        save(image)
    for drawing, visible in _views(case):
        image = Image.new("RGB", SIZE, "white")
        pen = ImageDraw.Draw(image)
        draw_infographic(pen, drawing, case.layout, visible)
        if case.cover and visible < _whole(drawing):
            cover(pen, drawing.tiers[visible - 1].item)
        write(pen, (40, 1190), case.note, 28)
        save(image)
    for _ in range(AD_FRAMES if case.ad else 0):
        image = Image.new("RGB", SIZE, "lightyellow")
        pen = ImageDraw.Draw(image)
        for row, text in enumerate(AD):
            write(pen, (30, 200 + 120 * row), text)
        save(image)
    return frames
