from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from gateway.ports import Provider
from gateway.shape import CutAnswer
from kernel.models import Drawing
from visuals.prompt import line_prompt

MIN_CHAIN = 2
LIST_SHARE = 0.5


class Line(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start: str
    end: str
    line: Literal["yes", "no"]


class Lines(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answers: list[Line]


def is_plain_chain(drawing: Drawing) -> bool:
    arrows = drawing.arrows
    if len(arrows) < MIN_CHAIN or any(arrow.label for arrow in arrows):
        return False
    starts, ends = {a.start for a in arrows}, {a.end for a in arrows}
    single = len(starts) == len(ends) == len(arrows)
    return single and len(starts | ends) == len(arrows) + 1


def seen_arrows(drawing: Drawing, image: Path, provider: Provider) -> tuple[Drawing, list[str]]:
    arrows = drawing.arrows
    try:
        answer = provider.complete(line_prompt(arrows), Lines.model_json_schema(), (image,))
        lines = Lines.model_validate_json(answer.text).answers
    except (CutAnswer, ValidationError):
        return drawing, []
    if len(lines) != len(arrows):
        return drawing, []
    seen = [arrow for arrow, row in zip(arrows, lines, strict=True) if row.line == "yes"]
    if len(seen) < LIST_SHARE * len(arrows):
        note = f"Dropped the arrows of the list '{drawing.title}': the frame shows no line"
        return drawing.model_copy(update={"arrows": []}), [note]
    notes = [
        f"Dropped the arrow '{arrow.start}' to '{arrow.end}': the frame shows no line"
        for arrow in arrows
        if arrow not in seen
    ]
    return drawing.model_copy(update={"arrows": seen}), notes
