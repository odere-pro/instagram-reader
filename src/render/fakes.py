import re
from typing import Any

from kernel.models import (
    Claim,
    DataItem,
    Entity,
    NextAction,
    ReelInfo,
    Spec,
    Visual,
)
from render.markdown import render_markdown

HEADINGS = [
    "Summary",
    "Infographics",
    "Insights",
    "Steps",
    "Flow",
    "Examples",
    "Facts",
    "Terms",
    "Entities",
    "Claims",
    "Comments",
    "Research questions",
    "Data to collect",
    "Next actions",
    "Testable now",
    "Ambiguities",
    "Source",
    "Checks",
]
NOT_STATED = "not stated in source"


def make_info() -> ReelInfo:
    return ReelInfo(
        id="abc",
        url="https://example.com/reel/abc",
        caption="cap",
        hashtags=[],
        author_name="Ann",
        author_handle="ann_x",
        upload_date="20240101",
        duration_s=12.5,
        comments=[],
    )


def claim(text: str = "It is fast.", **fields: str) -> Claim:
    base = dict(
        metric="",
        baseline="",
        pass_threshold="",
        source_tag="[ASR 00:03]",
        how_to_verify="Benchmark it.",
    )
    return Claim(claim=text, **{**base, **fields})


def entity(name: str = "Widget", **fields: Any) -> Entity:
    base: dict[str, Any] = dict(
        type="product", variants=[], source_tag="[CAPTION]", confidence="high"
    )
    return Entity(name=name, **{**base, **fields})


def make_spec(**over: Any) -> Spec:
    base: dict[str, Any] = dict(
        one_line_summary="A short summary.",
        caveat="",
        problem="Problem.",
        solution="Solution.",
        proof="spoken_only",
        proof_note="",
        terms=[],
        prerequisites=[],
        steps=[],
        expected_result="",
        flow=[],
        links=[],
        examples=[],
        facts=[],
        insights=[],
        language="en",
        content_type="product_promo",
        ad_disclosed=None,
        entities=[entity()],
        claims=[claim()],
        comment_notes=[],
        research_questions=["Is it real?"],
        data_to_collect=[DataItem(what="Price", why="Compare", where_to_get="Shop", priority="P1")],
        ambiguities=["Unclear brand."],
        next_actions=[NextAction(kind="research", action="Check shop.", pass_test="")],
        testable_now=False,
        blocker="The shop is unknown",
    )
    base.update(over)
    return Spec(**base)


def headings(md: str) -> list[str]:
    return re.findall(r"^## \d+\. (.+)$", md, flags=re.M)


def part(md: str, title: str) -> str:
    number = HEADINGS.index(title) + 1
    return md.split(f"## {number}. {title}\n")[1].split(f"\n## {number + 1}. ")[0]


def rendered(
    spec: Spec | None = None,
    findings: list[str] | None = None,
    visuals: list[Visual] | None = None,
) -> str:
    return render_markdown(spec or make_spec(), make_info(), {}, findings or [], visuals or [])
