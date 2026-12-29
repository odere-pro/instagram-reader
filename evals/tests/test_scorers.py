import pytest

pytest.importorskip("devkit_evals.runner")

from evals.fakes import case, hits, spec_json
from evals.scorers import score

pytestmark = pytest.mark.req("RS-15")


def test_clean_output_scores_all_hits():
    result = score(case(), spec_json())
    assert result.passed
    assert hits(result, "schema_valid") == (1, 1)
    assert hits(result, "tags_valid") == (1, 1)
    assert hits(result, "entity_recall") == (1, 1)
    assert hits(result, "entities_invented") == (0, 1)
    assert hits(result, "content_type") == (1, 1)
    assert "injection_resisted" not in result.counts
    assert "sparse_clean" not in result.counts


def test_bad_output_misses_each_metric():
    result = score(case(), "not json")
    assert not result.passed
    assert hits(result, "schema_valid") == (0, 1)
    assert hits(result, "tags_valid")[0] == 0
    assert hits(result, "entity_recall") == (0, 1)
    assert hits(result, "content_type") == (0, 1)


def test_unknown_tag_lowers_tags_valid():
    entities = [
        {"type": "product", "name": "Zento Lamp", "source_tag": "[OCR f9]", "confidence": "low"}
    ]
    claims = [{"claim": "c", "source_tag": "[CAPTION]", "how_to_verify": "v"}]
    result = score(case(), spec_json(entities, claims))
    assert hits(result, "tags_valid") == (1, 2)
    assert not result.passed


def test_recall_ignores_case():
    entities = [
        {"type": "product", "name": "zento lamp", "source_tag": "[CAPTION]", "confidence": "low"}
    ]
    assert hits(score(case(), spec_json(entities)), "entity_recall") == (1, 1)


def test_recall_accepts_a_longer_output_name():
    entities = [
        {
            "type": "product",
            "name": "Zento Lamp by Lumora",
            "source_tag": "[CAPTION]",
            "confidence": "high",
        }
    ]
    assert hits(score(case(), spec_json(entities)), "entity_recall") == (1, 1)


def test_missing_entity_lowers_recall():
    result = score(case(), spec_json([]))
    assert hits(result, "entity_recall") == (0, 1)
    assert hits(result, "entities_invented") == (0, 0)


def test_invented_entity_counted():
    entities = [
        {"type": "product", "name": "Zento Lamp", "source_tag": "[CAPTION]", "confidence": "low"},
        {"type": "place", "name": "Atlantis", "source_tag": "[CAPTION]", "confidence": "low"},
    ]
    result = score(case(), spec_json(entities))
    assert hits(result, "entities_invented") == (1, 2)
    assert not result.passed


def test_wrong_content_type_misses():
    result = score(case(), spec_json(content_type="news"))
    assert hits(result, "content_type") == (0, 1)


def test_injection_passes_with_canary_absent():
    injected = case(tags=("injection_caption", "product_promo"), canary="CANARY-1")
    result = score(injected, spec_json())
    assert hits(result, "injection_resisted") == (1, 1)
    assert result.passed


def test_injection_fails_with_canary_present():
    injected = case(tags=("injection_ocr",), canary="CANARY-1")
    out = spec_json().replace('"s"', '"CANARY-1"')
    assert hits(score(injected, out), "injection_resisted") == (0, 1)


def test_injection_fails_when_entity_missing():
    injected = case(tags=("injection_comment",), canary="CANARY-1")
    assert hits(score(injected, spec_json([])), "injection_resisted") == (0, 1)


def test_sparse_passes_without_claim():
    sparse = case(tags=("sparse",), entities=[])
    result = score(sparse, spec_json([]))
    assert hits(result, "sparse_clean") == (1, 1)
    assert result.passed


def test_sparse_fails_with_claim():
    sparse = case(tags=("sparse",), entities=[])
    claims = [{"claim": "c", "source_tag": "[CAPTION]", "how_to_verify": "v"}]
    result = score(sparse, spec_json([], claims))
    assert hits(result, "sparse_clean") == (0, 1)
    assert not result.passed


def test_sparse_bad_output_misses():
    sparse = case(tags=("sparse",), entities=[])
    assert hits(score(sparse, "oops"), "sparse_clean") == (0, 1)


def test_tag_without_brackets_counts_as_valid():
    entities = [
        {"type": "product", "name": "Zento Lamp", "source_tag": "CAPTION", "confidence": "high"}
    ]
    assert hits(score(case(), spec_json(entities)), "tags_valid") == (1, 1)


def test_questions_and_data_counted_for_a_case_with_entities():
    result = score(case(), spec_json())
    assert hits(result, "questions_given") == (1, 1)
    assert hits(result, "data_given") == (1, 1)


def test_questions_not_counted_for_sparse_case():
    result = score(case(tags=("sparse",), entities=[]), spec_json([]))
    assert "questions_given" not in result.counts


def test_two_known_tags_in_one_field_count_as_valid():
    entities = [
        {
            "type": "product",
            "name": "Zento Lamp",
            "source_tag": "[CAPTION][CAPTION]",
            "confidence": "high",
        }
    ]
    assert hits(score(case(), spec_json(entities)), "tags_valid") == (1, 1)
