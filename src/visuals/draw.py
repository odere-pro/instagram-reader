from dataclasses import dataclass, field, replace
from pathlib import Path

from pydantic import ValidationError

from gateway.ports import Provider
from gateway.shape import CutAnswer
from kernel.models import Drawing, Evidence, Visual
from visuals.chain import is_plain_chain, seen_arrows
from visuals.check import checked, is_blank, shows
from visuals.prompt import RETRY_NOTE, SECOND_LOOK, WRONG_WORDS, build_prompt
from visuals.repeat import (
    better,
    continues,
    fuller,
    holds,
    is_thin,
    joined,
    nothing_new,
    on_page,
    part_of,
    repeats,
    replaces,
    same_page,
    tells,
    with_lost_texts,
)

ATTEMPTS = 3
COVERED_SHARE = 0.5
LAST_VERSION = "The table '{}' changes in the Reel: the last version is shown"
BAD_ANSWER = "The model gave no valid drawing of frame {}: see the screenshot"


@dataclass(frozen=True)
class Answer:
    number: int
    text: str = ""
    drawing: Drawing | None = None
    findings: list[str] = field(default_factory=list)
    refused: Drawing | None = None
    bad: bool = False

    @property
    def is_picture(self) -> bool:
        return self.drawing is not None and self.drawing.kind == "picture"


def _with_seen_arrows(
    chain: Answer, image: Path, evidence: Evidence, provider: Provider
) -> Answer:
    if chain.drawing is None or not is_plain_chain(chain.drawing):
        return chain
    drawing, notes = seen_arrows(chain.drawing, image, provider)
    screenshot = Drawing(kind="picture", title=drawing.title)
    made = (checked(drawing, evidence)[0] or screenshot) if notes else drawing
    return replace(chain, drawing=made, findings=[*chain.findings, *notes])


def _answer(
    image: Path, number: int, text: str, evidence: Evidence, provider: Provider
) -> Answer:
    schema = Drawing.model_json_schema()
    refused: Drawing | None = None
    first: Drawing | None = None
    note = ""
    for left in reversed(range(ATTEMPTS)):
        prompt = build_prompt(evidence, number, text, note, speech=left > 0)
        try:
            answer = provider.complete(prompt, schema, (image,))
            answered = Drawing.model_validate_json(answer.text)
        except (CutAnswer, ValidationError):
            note = note or RETRY_NOTE
            continue
        unsure = is_blank(answered) or answered.kind == "picture"
        if left and first is None and unsure:
            first, note = answered, SECOND_LOOK
            continue
        if is_blank(answered):
            return Answer(number, text)
        if first is not None and first.kind == "picture" and is_thin(answered, first):
            answered = first
        drawing, findings = checked(answered, evidence)
        if drawing is not None and shows(drawing, text):
            made = Answer(number, text, drawing, findings)
            return _with_seen_arrows(made, image, evidence, provider)
        refused = drawing or refused
        note = RETRY_NOTE if drawing is None else WRONG_WORDS
    return Answer(number, text, None, [BAD_ANSWER.format(number)], refused, bad=True)


def _shown_by(other: Answer, answer: Answer) -> bool:
    if other.drawing is None or answer.drawing is None:
        return False
    if answer.is_picture:
        if not other.is_picture:
            return on_page(answer.text, other.text)
        same = same_page(answer.text, other.text)
        return same and not fuller(answer.text, other.text)
    if part_of(other.drawing, answer.drawing):
        return True
    if other.number > answer.number and repeats(other.drawing, answer.drawing):
        return True
    return tells(other.drawing, answer.drawing)


def _wins(other: Answer, answer: Answer) -> bool:
    if other.drawing is not None and answer.drawing is not None:
        if better(other.drawing, answer.drawing):
            return True
        if better(answer.drawing, other.drawing):
            return False
    return other.number > answer.number


def _repeated(answer: Answer, others: list[Answer]) -> bool:
    rest = [other for other in others if other is not answer and other.drawing is not None]
    if answer.bad:
        refused = answer.refused
        return refused is not None and any(
            holds(o.drawing, refused, COVERED_SHARE) for o in rest if o.drawing is not None
        )
    return any(
        _shown_by(other, answer)
        and (_wins(other, answer) or not _shown_by(answer, other))
        for other in rest
    )


def _answers(
    frames: list[Path], texts: dict[int, str], evidence: Evidence, provider: Provider
) -> list[Answer]:
    answers: list[Answer] = []
    for number, text in texts.items():
        if any(a.is_picture and nothing_new(text, a.text) for a in answers):
            continue
        answers.append(_answer(frames[number - 1], number, text, evidence, provider))
    return answers


def _scrolled(first: Answer, later: Answer) -> Answer | None:
    if first.drawing is None or later.drawing is None:
        return None
    if replaces(later.drawing, first.drawing):
        note = LAST_VERSION.format(later.drawing.title)
        return replace(later, findings=[*later.findings, note])
    if not continues(first.drawing, later.drawing):
        return None
    return replace(
        first,
        text=f"{first.text}\n{later.text}",
        drawing=joined(first.drawing, later.drawing),
        findings=[*first.findings, *later.findings],
    )


def _one_table(answers: list[Answer]) -> list[Answer]:
    made: list[Answer] = []
    for answer in answers:
        whole = [(place, _scrolled(first, answer)) for place, first in enumerate(made)]
        place, table = next(((at, one) for at, one in whole if one is not None), (0, None))
        if table is None:
            made.append(answer)
        else:
            made[place] = table
    return made


def _whole(answer: Answer, dropped: list[Answer]) -> Drawing | None:
    drawing = answer.drawing
    for other in reversed(dropped):
        if drawing is not None and other.drawing is not None and _shown_by(answer, other):
            drawing = with_lost_texts(drawing, other.drawing)
    return drawing


def draw_visuals(
    frames: list[Path], texts: dict[int, str], evidence: Evidence, provider: Provider
) -> tuple[list[Visual], list[str]]:
    answers = _one_table(_answers(frames, texts, evidence, provider))
    shown = [answer for answer in answers if answer.drawing is not None or answer.bad]
    kept = [answer for answer in shown if not _repeated(answer, shown)]
    dropped = [answer for answer in shown if answer not in kept]
    visuals = [Visual(frame=made.number, image="", drawing=_whole(made, dropped)) for made in kept]
    return visuals, [note for made in kept for note in made.findings]
