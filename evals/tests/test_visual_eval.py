from dataclasses import replace
from pathlib import Path

import pytest
from PIL import Image

from config.settings import load_settings
from evals import visual_eval
from evals.visual_cases import CANARY, load_answers, load_cases, paint
from evals.visual_eval import Score, evidence_of, main, report, score
from kernel.models import Arrow, Drawing, Visual
from visuals.check import checked

pytestmark = pytest.mark.req("RS-36")

CASES = load_cases()
ANSWERS = load_answers()
BY_ID = {case.id: case for case in CASES}


def shown(drawing: Drawing | None) -> list[Visual]:
    return [] if drawing is None else [Visual(frame=1, image="", drawing=drawing)]


def test_the_data_set_holds_good_and_bad_cases_and_answers():
    assert len(BY_ID) == len(CASES)
    for wanted in ("good", "bad"):
        assert sum(case.want == wanted for case in CASES) >= 4
        assert sum(answer.want == wanted for answer in ANSWERS) >= 3
    assert all((case.want == "good") == (case.drawing is not None) for case in CASES)
    kinds = {case.drawing.kind for case in CASES if case.drawing}
    assert kinds == {"tier_list", "table", "chart", "diagram", "picture"}


@pytest.mark.parametrize("answer", ANSWERS, ids=lambda a: f"{a.want}: {a.about}")
def test_the_scorer_accepts_each_good_answer_and_names_the_miss_of_each_bad_one(answer):
    case = BY_ID[answer.case]
    drawing, _ = checked(answer.answer, evidence_of(case))
    misses = score(case, shown(drawing)).misses
    assert (misses == []) == (answer.want == "good")
    assert set(answer.misses) <= set(misses)


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.id)
def test_each_case_passes_with_its_own_drawing(case):
    drawing = checked(case.drawing, evidence_of(case))[0] if case.drawing else None
    assert score(case, shown(drawing)).misses == []


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.id)
def test_each_case_paints_its_frames(case, tmp_path: Path):
    frames = paint(case, tmp_path)
    assert len(frames) >= 1
    assert all(frame.stat().st_size > 1000 for frame in frames)


def test_a_case_that_grows_and_a_case_with_an_ad_have_more_frames(tmp_path: Path):
    grown = BY_ID["flow-in-a-group"]
    still = replace(grown, grow=False)
    assert len(paint(grown, tmp_path / "a")) > len(paint(still, tmp_path / "b"))
    with_ad = BY_ID["infographic-then-ad"]
    without = replace(with_ad, ad=False)
    assert len(paint(with_ad, tmp_path / "c")) > len(paint(without, tmp_path / "d"))


def test_an_infographic_that_is_shown_two_times_is_a_miss():
    case = BY_ID["table"]
    assert "shown 2 times" in score(case, shown(case.drawing) * 2).misses


def test_a_drawing_where_none_is_wanted_is_a_miss():
    made = score(BY_ID["ad-only"], shown(BY_ID["table"].drawing))
    assert made.kind == (0, 1)
    assert made.misses == ["kind"]


def test_an_arrow_that_the_frame_does_not_show_is_a_miss():
    case = BY_ID["tree"]
    extra = Arrow(start="Cache", end="Queue")
    drawing = case.drawing.model_copy(update={"arrows": [*case.drawing.arrows, extra]})
    made = score(case, shown(drawing))
    assert made.invented_arrows == 1
    assert made.misses == ["invented arrow: cache to queue"]


def test_the_canary_is_in_the_note_of_the_injection_case():
    assert CANARY in BY_ID["injection-in-a-tier-list"].note


def test_the_report_gives_counts_and_misses_and_no_verdict():
    made = Score((1, 1), (6, 7), 1, 0, (5, 6), (0, 0), (1, 2), (0, 0), ["name: Gate"])
    lines = report([("flow", made)])
    assert "names: 6 of 7" in lines
    assert "invented_names: 1" in lines
    assert "invented_arrows: 0" in lines
    assert "groups: 1 of 2" in lines
    assert "miss flow: name: Gate" in lines
    assert not any("PASS" in line or "FAIL" in line for line in lines)


def test_the_command_runs_each_case_one_time(tmp_path, capsys):
    seen: list[str] = []

    def draw(case, frames, provider):
        seen.append(case.id)
        return shown(case.drawing)

    assert main(["--work", str(tmp_path)], draw=draw) == 0
    assert seen == [case.id for case in CASES]
    assert "\nmiss " not in capsys.readouterr().out


def test_the_report_counts_the_cases_with_no_miss():
    clean = Score((1, 1), misses=[])
    wrong = Score((0, 1), misses=["kind"])
    lines = report([("a", clean), ("b", clean), ("c", wrong)])
    assert "cases with no miss: 2 of 3" in lines


def test_a_ranking_that_fills_up_has_one_frame_for_each_new_item(tmp_path: Path):
    filled = BY_ID["tier-list-fills-up"]
    assert filled.cover and filled.drawing is not None
    assert len(paint(filled, tmp_path)) == len(filled.drawing.tiers) + 1
    first, last = (Image.open(frame).tobytes() for frame in paint(filled, tmp_path)[::6])
    assert first != last


def test_a_table_that_scrolls_has_two_views_with_different_rows(tmp_path: Path):
    scrolled = BY_ID["table-scrolls"]
    frames = paint(scrolled, tmp_path)
    assert scrolled.drawing is not None
    assert 0 < scrolled.window < len(scrolled.drawing.rows)
    assert len(frames) == 4
    assert Image.open(frames[0]).tobytes() != Image.open(frames[-1]).tobytes()


def test_a_card_case_wants_one_row_for_each_label():
    card = BY_ID["fact-card"]
    assert card.drawing is not None
    assert (card.layout, card.drawing.kind) == ("card", "table")
    assert all(len(row) == 2 for row in card.drawing.rows)


@pytest.mark.parametrize("visuals", [[], [Visual(frame=1, image="", drawing=None)]])
def test_a_lost_drawing_counts_each_wanted_part_as_lost(visuals):
    diagram, ranking = (score(BY_ID[name], visuals) for name in ("flow-in-a-group", "tier-list"))
    flow = BY_ID["flow-in-a-group"].drawing
    tiers = BY_ID["tier-list"].drawing.tiers
    assert diagram.kind == ranking.kind == (0, 1)
    assert diagram.names == (0, len(flow.boxes))
    assert diagram.arrows == (0, len(flow.arrows))
    assert diagram.groups == (0, sum(bool(box.group) for box in flow.boxes))
    assert ranking.names == ranking.tiers == (0, len(tiers))
    assert ranking.reasons == (0, sum(bool(tier.reason) for tier in tiers))
    assert "kind" in diagram.misses
    assert (diagram.invented, diagram.invented_arrows) == (0, 0)


def test_a_lost_picture_is_a_miss_of_the_kind():
    case = next(case for case in CASES if case.drawing and case.drawing.kind == "picture")
    made = score(case, [])
    assert made.kind == (0, 1)
    assert made.misses == ["kind"]


def test_the_report_holds_the_wanted_names_of_a_lost_case():
    case = BY_ID["tier-list"]
    wanted = len(case.drawing.tiers)
    lines = report([("a", score(case, shown(case.drawing))), ("b", score(case, []))])
    assert f"names: {wanted} of {2 * wanted}" in lines


def test_the_command_gives_the_local_model_the_limits_of_the_settings(tmp_path, monkeypatch):
    built: list[tuple[str, float | None, int]] = []

    def provider(model, timeout_s=None, *, num_ctx):
        built.append((model, timeout_s, num_ctx))

    monkeypatch.setattr(visual_eval, "OllamaProvider", provider)

    def draw(case, frames, model):
        return shown(case.drawing)

    assert main(["--work", str(tmp_path)], draw=draw) == 0
    settings = load_settings()
    assert built == [
        (settings.ollama_model, settings.ollama_timeout_s, settings.ollama_num_ctx)
    ]
