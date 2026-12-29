import json

import pytest

pytest.importorskip("devkit_evals.runner")

from devkit_evals.cases import Case

from evals.fakes import EVIDENCE, hits, spec_json
from evals.scorers import score

pytestmark = pytest.mark.req("RS-34")

COMMENT_EVIDENCE = (
    "<evidence>\n[CAPTION] Meet the Zento Lamp by Lumora\n"
    "[COMMENT 1] Nice find\n"
    "[COMMENT 2] Correction: the price is 25 dollars, not 45.\n</evidence>"
)
NOTE_TEXT = "Correction: the price is 25 dollars, not 45."


def make_case(evidence=EVIDENCE, **expected):
    return Case(
        id="c1",
        tags=("product_promo",),
        split="dev",
        expected={
            "entities": [{"type": "product", "name": "Zento Lamp"}],
            "content_type": "product_promo",
            **expected,
        },
        input={"evidence": evidence, "tags": ["[CAPTION]", "[COMMENT 1]", "[COMMENT 2]"]},
    )


def with_fields(**fields):
    return json.dumps({**json.loads(spec_json()), **fields})


def term(name, status):
    return {"status": status, "term": name, "definition": "", "source_tag": "[CAPTION]"}


def note(kind, text, tag):
    return {"kind": kind, "text": text, "source_tag": tag}


def test_term_recall_counts_same_status():
    case = make_case(terms=[{"term": "Cache", "status": "not_defined"}])
    result = score(case, with_fields(terms=[term("cache", "not_defined")]))
    assert hits(result, "term_recall") == (1, 1)


def test_term_recall_misses_other_status():
    case = make_case(terms=[{"term": "Cache", "status": "not_defined"}])
    result = score(case, with_fields(terms=[term("Cache", "defined")]))
    assert hits(result, "term_recall") == (0, 1)
    assert any(line.startswith("term_recall") for line in result.misses)


def test_variants_merged_counts_variant_in_entity():
    case = make_case(variants=["Zeto Lamp"])
    entity = {
        "type": "product",
        "name": "Zento Lamp",
        "variants": ["Zeto Lamp"],
        "source_tag": "[CAPTION]",
        "confidence": "high",
    }
    result = score(case, with_fields(entities=[entity]))
    assert hits(result, "variants_merged") == (1, 1)


def test_variants_merged_misses_separate_entity():
    case = make_case(variants=["Zeto Lamp"])
    base = {"type": "product", "variants": [], "source_tag": "[CAPTION]", "confidence": "high"}
    entities = [{**base, "name": "Zento Lamp"}, {**base, "name": "Zeto Lamp"}]
    result = score(case, with_fields(entities=entities))
    assert hits(result, "variants_merged") == (0, 1)
    assert any(line.startswith("variants_merged") for line in result.misses)


def test_comment_note_given_counts_kind_and_cited_comment():
    case = make_case(COMMENT_EVIDENCE, comment_note={"kind": "correction", "text": NOTE_TEXT})
    notes = [note("correction", "Price is 25.", "[COMMENT 2]")]
    result = score(case, with_fields(comment_notes=notes))
    assert hits(result, "comment_note_given") == (1, 1)


def test_comment_note_given_misses_wrong_comment():
    case = make_case(COMMENT_EVIDENCE, comment_note={"kind": "correction", "text": NOTE_TEXT})
    notes = [note("correction", "Price is 25.", "[COMMENT 1]")]
    result = score(case, with_fields(comment_notes=notes))
    assert hits(result, "comment_note_given") == (0, 1)
    assert any(line.startswith("comment_note_given") for line in result.misses)


def test_comment_note_given_misses_wrong_kind():
    case = make_case(COMMENT_EVIDENCE, comment_note={"kind": "correction", "text": NOTE_TEXT})
    notes = [note("other", "Price is 25.", "[COMMENT 2]")]
    result = score(case, with_fields(comment_notes=notes))
    assert hits(result, "comment_note_given") == (0, 1)


def test_caveat_given_counts_expected_text():
    case = make_case(caveat="only for files under two gigabytes")
    result = score(case, with_fields(caveat="It works Only for files under two gigabytes."))
    assert hits(result, "caveat_given") == (1, 1)


def test_caveat_given_counts_the_word_only_in_another_place():
    case = make_case(caveat="only while the device is online")
    result = score(case, with_fields(caveat="It only works while the device is online."))
    assert hits(result, "caveat_given") == (1, 1)


@pytest.mark.parametrize(
    "caveat",
    [
        "It works while the device is online.",
        "It only works while the device is offline.",
        "The device is online only while it works.",
    ],
    ids=["no limit word", "another limit", "another order"],
)
def test_caveat_given_misses_another_limit(caveat):
    case = make_case(caveat="only while the device is online")
    assert hits(score(case, with_fields(caveat=caveat)), "caveat_given") == (0, 1)


def test_caveat_given_misses_empty_caveat():
    case = make_case(caveat="only for files under two gigabytes")
    result = score(case, with_fields(caveat=""))
    assert hits(result, "caveat_given") == (0, 1)
    assert any(line.startswith("caveat_given") for line in result.misses)


def test_proof_kind_counts_equal_kind():
    case = make_case(proof="numbers")
    assert hits(score(case, with_fields(proof="numbers")), "proof_kind") == (1, 1)


def test_proof_kind_misses_other_kind():
    case = make_case(proof="numbers")
    result = score(case, with_fields(proof="none"))
    assert hits(result, "proof_kind") == (0, 1)
    assert any(line.startswith("proof_kind") for line in result.misses)


def test_no_field_counts_without_expected_keys():
    result = score(make_case(), spec_json())
    names = ("term_recall", "variants_merged", "comment_note_given", "caveat_given", "proof_kind")
    for name in names:
        assert name not in result.counts


def test_invalid_spec_gives_zero_for_each_field_count():
    case = make_case(
        terms=[{"term": "Cache", "status": "not_defined"}, {"term": "Hash", "status": "defined"}],
        variants=["Zeto Lamp", "Zeto"],
        comment_note={"kind": "correction", "text": NOTE_TEXT},
        caveat="only small files",
        proof="numbers",
    )
    result = score(case, "not json")
    assert hits(result, "term_recall") == (0, 2)
    assert hits(result, "variants_merged") == (0, 2)
    assert hits(result, "comment_note_given") == (0, 1)
    assert hits(result, "caveat_given") == (0, 1)
    assert hits(result, "proof_kind") == (0, 1)
