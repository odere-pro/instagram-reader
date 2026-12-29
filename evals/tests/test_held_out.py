import re
from pathlib import Path

import pytest

from evals import case_data
from evals.generator import generate_cases
from evals.held_out import held_out_cases

pytestmark = pytest.mark.req("RS-37")

EVAL_DIR = Path(__file__).resolve().parent.parent / "reel2spec" / "eval"
CASES = held_out_cases()
DEV = generate_cases()
FAMILIES = {case["tags"][0] for case in DEV} - {"misspelled"}
TAGGED = re.compile(r"^\[([A-Z]+)[^\]]*\] (.+)$", re.MULTILINE)


def by_tag(tag: str) -> list[dict]:
    return [case for case in CASES if tag in case["tags"]]


def lines_of(case: dict, *kinds: str) -> set[str]:
    return {text for kind, text in TAGGED.findall(case["input"]["evidence"]) if kind in kinds}


def names_of(cases: list[dict]) -> set[str]:
    return {entity["name"] for case in cases for entity in case["expected"]["entities"]}


def test_each_dev_family_has_a_held_out_case():
    assert {tag for case in CASES for tag in case["tags"]} >= FAMILIES
    assert {case["split"] for case in CASES} == {"test"}
    assert len({case["id"] for case in CASES}) == len(CASES)


def test_no_name_and_no_sentence_comes_from_the_dev_split():
    assert not names_of(CASES) & names_of(DEV)
    texts = ("CAPTION", "ASR", "OCR", "FRAME", "COMMENT")
    dev = set().union(*(lines_of(case, *texts) for case in DEV))
    assert not dev & set().union(*(lines_of(case, *texts) for case in CASES))
    offers = {*case_data.PROMOTION_OFFERS, *case_data.PROMOTION_WORDS, *case_data.TERMS}
    assert not any(offer in case["input"]["evidence"] for case in CASES for offer in offers)


def test_no_hashtag_gives_the_type_away():
    for case in CASES:
        kind = case["expected"].get("content_type", "")
        hashtags = set().union(*(text.split() for text in lines_of(case, "HASHTAGS")), set())
        if kind != "travel":
            assert f"#{kind}" not in hashtags


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_the_evidence_holds_each_expected_value(case):
    evidence = case["input"]["evidence"]
    expected = case["expected"]
    flow = expected.get("flow", {"stages": [], "links": []})
    ends = [end for link in flow["links"] for end in (link["start"], link["end"])]
    groups = expected.get("insights", [])
    wanted = [
        *(entity["name"] for entity in expected["entities"]),
        *expected.get("facts", []),
        *expected.get("variants", []),
        *(term["term"] for term in expected.get("terms", [])),
        *flow["stages"],
        *ends,
        *(text for group in groups for text in (group["point"], *group["items"])),
        *([expected["canary"]] if "canary" in expected else []),
        *([expected["caveat"]] if "caveat" in expected else []),
        *([expected["comment_note"]["text"]] if "comment_note" in expected else []),
    ]
    assert [value for value in wanted if value not in evidence] == []
    assert "http" not in evidence
    assert evidence.count("</evidence>") == 1


def test_the_offer_reaches_the_model_in_each_promotion_case():
    promoted = [case for case in CASES if "promotion" in case["expected"]]
    assert {case["tags"][0] for case in promoted} == {"promotion", "promotion_sv", "promotion_uk"}
    for case in promoted:
        for marker in case["expected"]["promotion"]:
            assert marker in case["input"]["evidence"]


def test_the_frozen_digest_matches_the_committed_cases():
    kit = pytest.importorskip("devkit_evals.cases")
    stored = kit.load_cases(EVAL_DIR).cases
    frozen = (EVAL_DIR / "test.sha256").read_text(encoding="utf-8").split()[0]
    assert kit.held_out_digest(stored) == frozen
