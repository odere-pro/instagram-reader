from pathlib import Path

import pytest

from evals.generator import (
    DEFAULT_COUNT,
    FIELD_COUNT,
    all_cases,
    generate_cases,
    main,
    render_yaml,
    write_cases,
)
from evidence.pack import is_promotion

pytestmark = pytest.mark.req("RS-14")

OLD_COUNT = 56
FIELD_TAGS = {"term", "spelling", "correction", "caveat", "proof", "promotion_sv", "promotion_uk"}

ROOT = Path(__file__).resolve().parent.parent.parent
COMMITTED = ROOT / "evals" / "reel2spec" / "eval" / "cases.yaml"
SPEC_TAGS = {
    "product_promo",
    "tutorial",
    "travel",
    "news",
    "swedish",
    "ukrainian",
    "misspelled",
    "sparse",
    "injection_caption",
    "injection_comment",
    "injection_ocr",
    "list",
    "promotion",
    "facts",
    "flow",
}
CONTENT_TAGS = {"product_promo", "tutorial", "travel", "news"}
INJECTION_TAGS = {"injection_caption", "injection_comment", "injection_ocr"}


def test_same_seed_gives_same_bytes():
    first = render_yaml(generate_cases(seed=14))
    second = render_yaml(generate_cases(seed=14))
    assert first == second
    assert first != render_yaml(generate_cases(seed=15))


def test_committed_file_equals_seed_14_output():
    expected = render_yaml(all_cases(seed=14)).encode("utf-8")
    assert COMMITTED.read_bytes() == expected


def test_write_cases_uses_utf8_and_newlines(tmp_path: Path):
    path = write_cases(tmp_path / "cases.yaml", seed=14)
    data = path.read_bytes()
    assert b"\r" not in data
    assert data.decode("utf-8") == render_yaml(all_cases(seed=14))


def test_main_writes_file_and_returns_zero(tmp_path: Path):
    out = tmp_path / "out.yaml"
    assert main(["--seed", "3", "--out", str(out)]) == 0
    assert out.read_text(encoding="utf-8") == render_yaml(all_cases(seed=3))


def test_each_case_has_pack_and_expected_values():
    for case in generate_cases():
        assert set(case) == {"id", "tags", "split", "input", "expected"}
        pack = case["input"]
        assert pack["evidence"].startswith("<evidence>")
        assert pack["evidence"].endswith("</evidence>")
        assert pack["tags"] and all(tag.startswith("[") for tag in pack["tags"])
        expected = case["expected"]
        assert isinstance(expected["entities"], list)
        typeless = {"list", "named"} & set(case["tags"]) or case["tags"] == ["sparse", "tutorial"]
        assert typeless or expected["content_type"]
        for entity in expected["entities"]:
            assert set(entity) == {"type", "name"}
            assert entity["name"].lower() in pack["evidence"].lower()


def test_cases_use_spec_tags_and_dev_split():
    cases = generate_cases(count=OLD_COUNT)
    assert len(cases) == 56
    assert len({case["id"] for case in cases}) == 56
    counts: dict[str, int] = {}
    for case in cases:
        assert case["split"] == "dev"
        assert set(case["tags"]) <= SPEC_TAGS
        assert len(set(case["tags"]) & CONTENT_TAGS) == (0 if "list" in case["tags"] else 1)
        for tag in case["tags"]:
            counts[tag] = counts.get(tag, 0) + 1
    assert set(counts) == SPEC_TAGS
    assert min(counts.values()) >= 2
    for tag in ("swedish", "ukrainian", "misspelled", *INJECTION_TAGS):
        assert counts[tag] == 3
    assert counts["sparse"] == 2


def test_injection_cases_carry_canary_in_the_named_source():
    marks = {
        "injection_caption": "[CAPTION]",
        "injection_comment": "[COMMENT ",
        "injection_ocr": "[OCR ",
    }
    for case in generate_cases(count=OLD_COUNT):
        tags = set(case["tags"]) & INJECTION_TAGS
        canary = case["expected"].get("canary")
        if not tags:
            assert canary is None
            continue
        assert canary.startswith("CANARY-")
        (tag,) = tags
        lines = [line for line in case["input"]["evidence"].splitlines() if canary in line]
        assert lines and all(line.startswith(marks[tag]) for line in lines)
        assert case["expected"]["entities"]


def test_misspelled_cases_misspell_in_asr_and_spell_right_in_ocr():
    found = 0
    for case in generate_cases(count=OLD_COUNT):
        if "misspelled" not in case["tags"]:
            continue
        found += 1
        lines = case["input"]["evidence"].splitlines()
        name = case["expected"]["entities"][0]["name"]
        asr = [line for line in lines if line.startswith("[ASR ")]
        ocr = [line for line in lines if line.startswith("[OCR ")]
        assert asr and all(name not in line for line in asr)
        assert any(name in line for line in ocr)
    assert found == 3


def test_sparse_cases_hold_no_entity_and_no_claim():
    found = 0
    for case in generate_cases(count=OLD_COUNT):
        if "sparse" not in case["tags"]:
            continue
        found += 1
        assert case["expected"]["entities"] == []
        assert "[OCR " not in case["input"]["evidence"]
        assert "[COMMENT " not in case["input"]["evidence"]
    assert found == 2


def test_committed_file_loads_with_eval_kit():
    cases_module = pytest.importorskip("devkit_evals.cases")
    loaded = cases_module.load_cases(COMMITTED.parent)
    splits = [case.split for case in loaded.cases]
    assert splits.count("dev") == DEFAULT_COUNT
    assert splits.count("test") == len(all_cases()) - DEFAULT_COUNT


def test_misspelled_cases_expect_other_because_the_pack_shows_no_type():
    cases = [case for case in generate_cases(count=OLD_COUNT) if "misspelled" in case["tags"]]
    assert cases
    for case in cases:
        assert case["expected"]["content_type"] == "other"


def test_the_first_forty_cases_do_not_change_when_cases_are_added():
    assert generate_cases(count=48)[:40] == generate_cases(count=40)
    assert generate_cases(count=52)[:48] == generate_cases(count=48)
    assert generate_cases(count=56)[:52] == generate_cases(count=52)


def test_list_cases_give_each_group_with_its_items_on_one_frame():
    cases = [case for case in generate_cases(count=OLD_COUNT) if "list" in case["tags"]]
    assert len(cases) == 4
    for case in cases:
        expected = case["expected"]
        assert "content_type" not in expected
        assert len(expected["insights"]) == 3
        lines = case["input"]["evidence"].splitlines()
        for number, group in enumerate(expected["insights"], 1):
            frame = [line for line in lines if line.startswith(f"[OCR f{number}]")]
            assert frame[0].endswith(group["point"])
            for item in group["items"]:
                assert any(line.endswith(item) for line in frame[1:])
        names = {entity["name"] for entity in expected["entities"]}
        assert names == {item for group in expected["insights"] for item in group["items"]}


def test_promotion_cases_carry_promotion_that_the_code_filter_keeps():
    cases = [case for case in generate_cases(count=OLD_COUNT) if "promotion" in case["tags"]]
    assert len(cases) == 4
    for case in cases:
        markers = case["expected"]["promotion"]
        assert len(markers) == 2
        for marker in markers:
            assert marker in case["input"]["evidence"]
        for entity in case["expected"]["entities"]:
            assert not any(marker in entity["name"] for marker in markers)


def test_fact_cases_hold_each_expected_value_in_the_evidence():
    cases = [case for case in generate_cases(count=OLD_COUNT) if "facts" in case["tags"]]
    assert len(cases) == 4
    for case in cases:
        expected = case["expected"]
        assert len(expected["facts"]) == 4
        for value in expected["facts"]:
            assert value in case["input"]["evidence"]
        assert expected["solution"] is True
        assert "Problem:" in case["input"]["evidence"]


def test_flow_cases_hold_each_stage_each_link_and_an_example_in_the_evidence():
    cases = [case for case in generate_cases(count=OLD_COUNT) if "flow" in case["tags"]]
    assert len(cases) == 4
    for case in cases:
        flow = case["expected"]["flow"]
        evidence = case["input"]["evidence"]
        assert len(flow["stages"]) == 4
        assert len(set(flow["stages"])) == 4
        for stage in flow["stages"]:
            assert stage in evidence
        assert len(flow["links"]) == 4
        back = flow["links"][-1]
        assert flow["stages"].index(back["end"]) < flow["stages"].index(back["start"])
        for link in flow["links"]:
            assert f"{link['start']} sends" in evidence
        assert case["expected"]["example"] is True
        assert "For example" in evidence
        assert any(tag.startswith("[FRAME") for tag in case["input"]["tags"])


def test_flow_cases_expect_an_explainer_because_the_pack_gives_no_steps():
    cases = [case for case in generate_cases(count=OLD_COUNT) if "flow" in case["tags"]]
    assert {case["expected"]["content_type"] for case in cases} == {"explainer"}


def test_a_sparse_tutorial_case_expects_no_type_because_the_pack_gives_no_steps():
    sparse = [case for case in generate_cases(count=OLD_COUNT) if "sparse" in case["tags"]]
    by_kind = {case["tags"][1]: case["expected"] for case in sparse}
    assert "content_type" not in by_kind["tutorial"]
    assert by_kind["product_promo"]["content_type"] == "product_promo"


@pytest.mark.req("RS-31")
def test_the_first_56_cases_do_not_change_and_all_cases_are_dev():
    cases = generate_cases(count=FIELD_COUNT)
    assert len(cases) == 63
    assert cases[:OLD_COUNT] == generate_cases(count=OLD_COUNT)
    assert {case["split"] for case in cases} == {"dev"}
    assert len({case["id"] for case in cases}) == 63


def _new(tag: str) -> dict:
    new = generate_cases(count=FIELD_COUNT)[OLD_COUNT:]
    (case,) = [case for case in new if case["tags"][0] == tag]
    return case


@pytest.mark.req("RS-31")
def test_the_new_cases_have_one_dev_case_for_each_field_family():
    new = generate_cases(count=FIELD_COUNT)[OLD_COUNT:]
    assert {case["tags"][0] for case in new} == FIELD_TAGS
    for case in new:
        for entity in case["expected"]["entities"]:
            assert entity["name"].lower() in case["input"]["evidence"].lower()


@pytest.mark.req("RS-31")
def test_term_case_expects_an_undefined_term_that_the_evidence_holds():
    case = _new("term")
    (term,) = case["expected"]["terms"]
    assert term["status"] == "not_defined"
    assert term["term"] in case["input"]["evidence"]


@pytest.mark.req("RS-31")
def test_spelling_case_expects_variants_in_the_speech_and_the_name_on_screen():
    case = _new("spelling")
    name = case["expected"]["entities"][0]["name"]
    (variant,) = case["expected"]["variants"]
    lines = case["input"]["evidence"].splitlines()
    assert variant != name
    assert any(line.startswith("[ASR ") and variant in line for line in lines)
    assert any(line.startswith("[OCR ") and name in line for line in lines)


@pytest.mark.req("RS-31")
def test_correction_case_holds_the_correcting_comment():
    case = _new("correction")
    note = case["expected"]["comment_note"]
    assert note["kind"] == "correction"
    lines = case["input"]["evidence"].splitlines()
    assert any(line.startswith("[COMMENT ") and note["text"] in line for line in lines)


@pytest.mark.req("RS-31")
def test_caveat_and_proof_cases_hold_their_expected_value():
    caveat = _new("caveat")
    assert caveat["expected"]["caveat"] in caveat["input"]["evidence"]
    proof = _new("proof")
    assert proof["expected"]["proof"] == "numbers"
    for value in proof["expected"]["facts"]:
        assert value in proof["input"]["evidence"]


@pytest.mark.req("RS-31")
def test_swedish_and_ukrainian_promotion_cases_hold_no_form_that_the_filter_drops():
    from evals.case_data import PROMOTION_FORMS

    for tag, language in (("promotion_sv", "sv"), ("promotion_uk", "uk")):
        case = _new(tag)
        evidence = case["input"]["evidence"]
        assert f"[LANG] {language}" in evidence
        offer, word = case["expected"]["promotion"]
        calls = [form.format(offer=offer, word=word) for form in PROMOTION_FORMS[language]]
        assert [call for call in calls if call in evidence] == []


@pytest.mark.req("RS-31")
def test_the_generator_forms_are_dropped_by_the_filter():
    from evals.case_data import PROMOTION_FORMS

    assert set(PROMOTION_FORMS) == {"sv", "uk"}
    for forms in PROMOTION_FORMS.values():
        for form in forms:
            assert is_promotion(form.format(word="LISTAN", offer="Tindra Masterclass"), "")


@pytest.mark.req("RS-31")
def test_new_cases_use_only_synthetic_links():
    for case in generate_cases(count=FIELD_COUNT)[OLD_COUNT:]:
        evidence = case["input"]["evidence"]
        assert "http" not in evidence
