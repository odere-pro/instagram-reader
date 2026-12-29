from typing import Any

from gateway.ports import LlmResult
from kernel.models import (
    Claim,
    DataItem,
    Entity,
    Evidence,
    Fact,
    FlowStep,
    Insight,
    NextAction,
    Spec,
    Term,
)

NAME_SCHEMA = "NameKind"
NO_KIND = '{"kind": "none"}'


class FakeProvider:
    def __init__(self, answers: list[str], kinds: list[str] | tuple[str, ...] = ()) -> None:
        self.answers = list(answers)
        self.kinds = list(kinds)
        self.calls: list[tuple[str, dict | None]] = []
        self.name_calls: list[str] = []
        self.name_schemas: list[dict] = []

    def complete(self, prompt, schema=None, images=()):
        if schema and schema.get("title") == NAME_SCHEMA:
            self.name_calls.append(prompt)
            self.name_schemas.append(schema)
            return LlmResult(self.kinds.pop(0) if self.kinds else NO_KIND, "fake", 1, 1, 1)
        self.calls.append((prompt, schema))
        return LlmResult(self.answers.pop(0), "fake", 1, 1, 1)


def ent(**fields) -> Entity:
    return Entity(**{"variants": [], **fields})


def clm(**fields) -> Claim:
    return Claim(**{"metric": "", "baseline": "", "pass_threshold": "", **fields})


def make_spec(**over) -> Spec:
    data: dict[str, Any] = dict(
        one_line_summary="A demo",
        caveat="",
        problem="Problem.",
        solution="Solution.",
        proof="numbers",
        proof_note="",
        terms=[],
        prerequisites=[],
        steps=[],
        expected_result="",
        comment_notes=[],
        testable_now=False,
        blocker="",
        flow=[],
        links=[],
        examples=[],
        facts=[],
        insights=[
            Insight(kind="mapping", point="Speed", details=["fast"], source_tag="[ASR 00:01]")
        ],
        language="en",
        content_type="product_promo",
        ad_disclosed=None,
        entities=[
            ent(type="product", name="Acme Widget", source_tag="[CAPTION]", confidence="high")
        ],
        claims=[clm(claim="It is fast", source_tag="[ASR 00:01]", how_to_verify="Test it")],
        research_questions=["Is it fast?"],
        data_to_collect=[
            DataItem(what="Speed test", why="verify", where_to_get="maker site", priority="P1")
        ],
        ambiguities=[],
        next_actions=[],
    )
    data.update(over)
    return Spec(**data)


EVIDENCE = Evidence(
    text="<evidence>\n[CAPTION] I love the acme widget\n[ASR 00:01] it is fast\n</evidence>",
    tags=["[CAPTION]", "[ASR 00:01]"],
)


GROUNDS = Evidence(
    text=(
        "<evidence>\n[CAPTION] Run Pelu Editor 2.4 with 8 GB of memory\n"
        "[ASR 00:01] First open Pelu Editor and make a project\n"
        "[OCR f1] pip install pelu\n[OCR f2] Coding | Zento Lamp\n"
        "[FRAME f2] The slide shows a limit of 4096 tokens\n</evidence>"
    ),
    tags=["[CAPTION]", "[ASR 00:01]", "[OCR f1]", "[OCR f2]", "[FRAME f2]"],
)


def fact(value, tag="[CAPTION]", kind="number", name="memory", unit=""):
    return Fact(kind=kind, name=name, value=value, unit=unit, source_tag=tag)


FLOW_EVIDENCE = Evidence(
    text=(
        "<evidence>\n[ASR 00:01] The gate checks the action. If it fails it tries again.\n"
        "[OCR f3] Context Builder | LLM | Policy Gate\n"
        "[FRAME f3] Policy Gate sends approved to Tools. Tools sends tool result back to LLM.\n"
        "</evidence>"
    ),
    tags=["[ASR 00:01]", "[OCR f3]", "[FRAME f3]"],
)


def step(name, tag="[OCR f3]"):
    return FlowStep(name=name, role="does a thing", source_tag=tag)


NGRAM = Evidence(
    text=(
        "<evidence>\n[CAPTION] A trick for local models\n"
        "[ASR 00:01] Run the Kwinn 4 model with a higher quant ngram table.\n"
        "[ASR 00:06] We had better KL divergence with no effect on speed. It is 10 gigs more.\n"
        "[OCR f2] Qwen 4\n"
        "[COMMENT 1] Can I do that in llama?\n[COMMENT 2] Nice\n</evidence>"
    ),
    tags=["[CAPTION]", "[ASR 00:01]", "[ASR 00:06]", "[OCR f2]", "[COMMENT 1]", "[COMMENT 2]"],
)
BARE: dict[str, list[Any]] = dict(entities=[], claims=[], insights=[])


def term(name, status="not_defined", definition="", tag="[ASR 00:01]"):
    return Term(status=status, term=name, definition=definition, source_tag=tag)


def action(kind, text="Do it", pass_test=""):
    return NextAction(kind=kind, action=text, pass_test=pass_test)
