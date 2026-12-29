from typing import Literal

import pytest

from kernel.models import Evidence, FlowStep, Insight, NextAction, Term
from spec.clean import tidy
from spec.fakes import BARE, fact, make_spec
from spec.ground import ground_spec

pytestmark = pytest.mark.req("RS-10")


def pack(*lines: str) -> Evidence:
    tags = list(dict.fromkeys(line.split("] ")[0] + "]" for line in lines))
    return Evidence(text="\n".join(["<evidence>", *lines, "</evidence>"]), tags=tags)


def grounded(evidence: Evidence, **fields):
    return ground_spec(make_spec(**{**BARE, **fields}), evidence)


def command(value: str, tag: str, name="zento setup"):
    return fact(value, tag=tag, kind="command", name=name)


SCREENS = pack("[OCR f1] $ zento-se", "[OCR f2] $ zento-", "[OCR f3] $ zento-setu now")


def test_one_command_that_the_screen_cuts_is_one_fact_with_a_finding() -> None:
    given = [command("$ zento-se", "[OCR f1]"), command("$ zento-", "[OCR f2]")]
    spec, remarks = grounded(SCREENS, facts=given)
    assert [f.value for f in spec.facts] == ["$ zento-setu"]
    assert ["cut" in r and "$ zento-setu" in r for r in remarks if "command" in r] == [True]


COVERED = pack(
    "[OCR f1] $ | zento",
    "[OCR f2] $ zento2-se",
    "[OCR f3] $ zento2-set.",
    "[OCR f4] $ zento2-setu",
    "[OCR f5] $ zento2-setur",
)


def test_the_parts_of_a_covered_command_with_three_names_are_one_fact() -> None:
    given = [
        command("$ zento", "[OCR f1]", "zento command"),
        command("$ zento2-se", "[OCR f2]", "zento2-se command"),
        command("$ zento2-set", "[OCR f3]", "zento2-set command"),
    ]
    spec, remarks = grounded(COVERED, facts=given)
    assert [f.value for f in spec.facts] == ["$ zento2-setu"]
    assert sum("cuts the command" in remark for remark in remarks) == 1


@pytest.mark.parametrize("piece", ["$ zento", "$ zento2-se", "$ zento2-set"])
def test_one_part_of_a_covered_command_becomes_the_longest_form(piece: str) -> None:
    spec, remarks = grounded(COVERED, facts=[command(piece, "[OCR f2]")])
    assert [f.value for f in spec.facts] == ["$ zento2-setu"]
    assert sum("cuts the command" in remark for remark in remarks) == 1


@pytest.mark.parametrize(
    ("value", "others"),
    [
        ("make test", ["make tests"]),
        ("python", ["python3", "python3.12"]),
        ("npm run", ["npm run build", "npm run lint"]),
        ("$ zento-setup", ["$ zento-se", "$ zento-set"]),
    ],
)
def test_one_command_that_no_frame_cuts_twice_stays(value: str, others: list[str]) -> None:
    screens = [f"[OCR f{n}] {text}" for n, text in enumerate([value, *others], 1)]
    spec, remarks = grounded(pack(*screens), facts=[command(value, "[OCR f1]")])
    assert [f.value for f in spec.facts] == [value]
    assert not any("cut" in remark for remark in remarks)


@pytest.mark.parametrize(
    ("first", "second", "names"),
    [
        ("npm run", "npm run build", ("zento", "zento")),
        ("python", "python3", ("one", "two")),
        ("git", "github", ("one", "two")),
        ("$ zento-a", "$ zento-b", ("zento", "zento")),
    ],
)
def test_two_commands_stay_two(first: str, second: str, names: tuple[str, str]) -> None:
    evidence = pack(f"[OCR f1] {first}", f"[OCR f2] {second}")
    given = [
        command(value, tag, name)
        for value, tag, name in zip((first, second), ("[OCR f1]", "[OCR f2]"), names, strict=True)
    ]
    spec, remarks = grounded(evidence, facts=given)
    assert [f.value for f in spec.facts] == [first, second]
    assert not any("cut" in remark for remark in remarks)


LIBRARY = pack("[OCR f1] OUTER LOOP", "[OCR f1] Tip library", "[OCR f1] Retain proof and changes")


def loops(detail: str) -> list[Insight]:
    return [Insight(kind="mapping", point="Loops", details=[detail], source_tag="[OCR f1]")]


def test_an_item_with_another_verb_form_stays_with_a_finding() -> None:
    detail = "Outer loop: tip library that retains proof and changes"
    spec, remarks = grounded(LIBRARY, insights=loops(detail))
    assert spec.insights[0].details == [detail]
    assert any(r.startswith("Check 1 of 1") for r in remarks)


@pytest.mark.parametrize("word", ["deletes", "retails", "library2"])
def test_an_item_with_a_word_that_the_source_lacks_goes(word: str) -> None:
    detail = f"Outer loop: tip library that {word} proof"
    assert grounded(LIBRARY, insights=loops(detail))[0].insights[0].details == []


@pytest.mark.parametrize(
    ("text", "clean"),
    [
        ("Run one task, source_tag: [OCR f1].", "Run one task"),
        ("Run one task, source_tag: .", "Run one task"),
        ("Run one task. source_tag:", "Run one task."),
        ("Set source_tag: x in the file", "Set source_tag: x in the file"),
    ],
)
def test_a_field_name_at_the_end_of_a_text_goes(text: str, clean: str) -> None:
    assert tidy(text) == clean


def test_a_pass_test_ends_with_no_field_name() -> None:
    action = NextAction(kind="build", action="Build it", pass_test="It runs, source_tag: .")
    assert grounded(LIBRARY, next_actions=[action])[0].next_actions[0].pass_test == "It runs"


def stage(role: str) -> FlowStep:
    return FlowStep(name="Outer loop", role=role, source_tag="[OCR f1]")


def loop_term(definition="") -> Term:
    status: Literal["defined", "not_defined"] = "defined" if definition else "not_defined"
    return Term(status=status, term="Outer loop", definition=definition, source_tag="[OCR f1]")


def test_a_term_takes_the_definition_of_its_stage() -> None:
    role = "Tip library that retains proof and changes."
    spec, _ = grounded(LIBRARY, terms=[loop_term()], flow=[stage(role)])
    assert (spec.terms[0].status, spec.terms[0].definition) == ("defined", role)
    assert not any("does not define" in point for point in spec.ambiguities)


@pytest.mark.parametrize("role", ["", "Trains a new robot every night."])
def test_a_term_takes_no_role_that_the_evidence_does_not_hold(role: str) -> None:
    spec, _ = grounded(LIBRARY, terms=[loop_term()], flow=[stage(role)])
    assert (spec.terms[0].status, spec.terms[0].definition) == ("not_defined", "")


def test_a_term_with_its_own_definition_keeps_it() -> None:
    given = [loop_term("Tip library")]
    spec, _ = grounded(LIBRARY, terms=given, flow=[stage("Retain proof and changes")])
    assert spec.terms[0].definition == "Tip library"
