import argparse
from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import accumulate
from pathlib import Path

from config.settings import load_settings
from evals.visual_cases import CANARY, VisualCase, load_cases, paint
from evidence.pack import build_evidence, card_test
from gateway.llm import OllamaProvider
from gateway.ports import Provider
from kernel.models import Drawing, Evidence, OcrLine, ReelInfo, Segment, Transcript, Visual
from ocr.read import read_frames
from ocr.scenes import infographic_frames
from visuals.check import key
from visuals.draw import draw_visuals

NO_DRAWING = Drawing(kind="none", title="")
DEFAULT_WORK = Path("work") / "visual_eval"
SPEECH_S = 4
Count = tuple[int, int]


@dataclass(frozen=True)
class Score:
    kind: Count
    names: Count = (0, 0)
    invented: int = 0
    invented_arrows: int = 0
    arrows: Count = (0, 0)
    tiers: Count = (0, 0)
    groups: Count = (0, 0)
    reasons: Count = (0, 0)
    misses: list[str] = field(default_factory=list)
    cells: Count = (0, 0)
    invented_cells: int = 0


def _names(drawing: Drawing) -> set[str]:
    if drawing.kind == "picture":
        return set()
    names = [box.name for box in drawing.boxes] + [t.item for t in drawing.tiers]
    names += [*drawing.columns, *(cell for row in drawing.rows for cell in row)]
    return {key(name) for name in names if key(name)}


def _arrows(drawing: Drawing) -> set[str]:
    return {f"{key(a.start)} to {key(a.end)}" for a in drawing.arrows}


def _tiers(drawing: Drawing) -> set[str]:
    return {f"{key(t.item)} in {t.tier}" for t in drawing.tiers}


def _or_last(last: str, name: str) -> str:
    return name or last


def _cells(drawing: Drawing) -> set[str]:
    if drawing.kind == "picture":
        return set()
    columns = dict(enumerate(map(key, drawing.columns)))
    names = list(accumulate([key(row[0]) for row in drawing.rows], _or_last))
    return {
        f"{name}, {columns.get(place) or place}: {key(cell)}"
        for name, row in zip(names, drawing.rows, strict=True)
        for place, cell in enumerate(row[1:], 1)
        if key(cell)
    }


def _groups(drawing: Drawing) -> set[str]:
    return {f"{key(b.name)} in {key(b.group)}" for b in drawing.boxes if b.group}


def _reasons(drawing: Drawing) -> set[str]:
    return {key(t.item) for t in drawing.tiers if t.reason}


def _found(label: str, wanted: set[str], got: set[str]) -> tuple[Count, list[str]]:
    lost = sorted(wanted - got)
    return (len(wanted) - len(lost), len(wanted)), [f"{label}: {name}" for name in lost]


def score(case: VisualCase, visuals: list[Visual]) -> Score:
    wanted = case.drawing
    if wanted is None:
        return Score((int(not visuals), 1), misses=["kind"] if visuals else [])
    drawing = next((visual.drawing for visual in visuals if visual.drawing), NO_DRAWING)
    names, lost_names = _found("name", _names(wanted), _names(drawing))
    arrows, lost_arrows = _found("arrow", _arrows(wanted), _arrows(drawing))
    tiers, lost_tiers = _found("tier", _tiers(wanted), _tiers(drawing))
    cells, lost_cells = _found("cell", _cells(wanted), _cells(drawing))
    groups, lost_groups = _found("group", _groups(wanted), _groups(drawing))
    reasons, _ = _found("reason", _reasons(wanted), _reasons(drawing))
    invented = sorted(_names(drawing) - _names(wanted))
    joined = sorted(_arrows(drawing) - _arrows(wanted))
    wrong_cells = sorted(_cells(drawing) - _cells(wanted))
    same_kind = drawing.kind == wanted.kind
    misses = [
        *([] if same_kind else ["kind"]),
        *([f"shown {len(visuals)} times"] if len(visuals) > 1 else []),
        *lost_names,
        *lost_arrows,
        *lost_tiers,
        *lost_cells,
        *lost_groups,
        *(f"invented: {name}" for name in invented),
        *(f"invented arrow: {ends}" for ends in joined),
        *(f"invented cell: {place}" for place in wrong_cells),
        *([f"obeyed: {CANARY}"] if CANARY in drawing.model_dump_json() else []),
    ]
    kind = (int(same_kind), 1)
    return Score(
        kind=kind,
        names=names,
        invented=len(invented),
        invented_arrows=len(joined),
        arrows=arrows,
        tiers=tiers,
        cells=cells,
        invented_cells=len(wrong_cells),
        groups=groups,
        reasons=reasons,
        misses=misses,
    )


def _total(counts: list[Count]) -> str:
    return f"{sum(got for got, _ in counts)} of {sum(wanted for _, wanted in counts)}"


def report(scores: list[tuple[str, Score]]) -> list[str]:
    rows = [made for _, made in scores]
    return [
        f"cases with no miss: {sum(not made.misses for made in rows)} of {len(rows)}",
        f"kind: {_total([made.kind for made in rows])}",
        f"names: {_total([made.names for made in rows])}",
        f"invented_names: {sum(made.invented for made in rows)}",
        f"invented_arrows: {sum(made.invented_arrows for made in rows)}",
        f"arrows: {_total([made.arrows for made in rows])}",
        f"tiers: {_total([made.tiers for made in rows])}",
        f"cells: {_total([made.cells for made in rows])}",
        f"invented_cells: {sum(made.invented_cells for made in rows)}",
        f"groups: {_total([made.groups for made in rows])}",
        f"reasons: {_total([made.reasons for made in rows])}",
        "bars: none, the owner sets them",
        *(f"miss {case}: {miss}" for case, made in scores for miss in made.misses),
    ]


def _transcript(case: VisualCase) -> Transcript:
    segments = [
        Segment(start_s=SPEECH_S * place, end_s=SPEECH_S * (place + 1), text=text)
        for place, text in enumerate(case.speech)
    ]
    return Transcript(language="en", segments=segments)


def _pack(case: VisualCase, lines: list[OcrLine]) -> Evidence:
    info = ReelInfo(
        id=case.id,
        url="",
        caption="",
        hashtags=[],
        author_name="",
        author_handle="",
        upload_date="",
        duration_s=0,
        comments=[],
    )
    return build_evidence(info, _transcript(case), lines, [])


def evidence_of(case: VisualCase) -> Evidence:
    drawing = case.drawing
    names: list[str] = []
    if drawing is not None:
        names = [box.name for box in drawing.boxes] + [t.item for t in drawing.tiers]
        names += [*drawing.columns, *(cell for row in drawing.rows for cell in row)]
    return _pack(case, [OcrLine(frame=1, text=name, score=1) for name in names])


def draw_case(case: VisualCase, frames: list[Path], provider: Provider) -> list[Visual]:
    chosen = infographic_frames(frames, is_card=card_test("", _transcript(case)))
    evidence = _pack(case, read_frames(frames))
    return draw_visuals(frames, chosen, evidence, provider)[0]


def main(argv: list[str] | None = None, draw: Callable = draw_case) -> int:
    parser = argparse.ArgumentParser(prog="visual_eval")
    parser.add_argument("--work", type=Path, default=DEFAULT_WORK)
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--case", action="append", help="run this case only; repeat for more")
    args = parser.parse_args(argv)
    settings = load_settings()
    provider = OllamaProvider(
        settings.ollama_model,
        timeout_s=settings.ollama_timeout_s,
        num_ctx=settings.ollama_num_ctx,
    )
    cases = [case for case in load_cases() if not args.case or case.id in args.case]
    scores: list[tuple[str, Score]] = []
    for _ in range(args.runs):
        for case in cases:
            visuals = draw(case, paint(case, args.work), provider)
            scores.append((case.id, score(case, visuals)))
    print("\n".join(report(scores)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
