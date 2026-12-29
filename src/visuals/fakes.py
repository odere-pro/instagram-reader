from typing import Any

from gateway.ports import LlmResult
from kernel.models import Arrow, Box, Drawing, Evidence, TierItem

EVIDENCE = Evidence(
    text=(
        "<evidence>\n"
        "[CAPTION] How a gate works\n"
        "[ASR 00:01] Model A is an S tier. It is the fastest of the group.\n"
        "[ASR 00:05] Model B is a B tier. It costs 5 dollars.\n"
        "[OCR f3] User Goal | Gate\n"
        "[OCR f3] Docs | Tools\n"
        "[OCR f3] ModelA | Model B\n"
        "[OCR f3] Build | 1 min\n"
        "[FRAME f3] A diagram with a gate.\n"
        "[FRAME f9] Another frame.\n"
        "[COMMENT 1] nice\n"
        "</evidence>"
    ),
    tags=[],
)


class FakeProvider:
    def __init__(self, answers: list[str]) -> None:
        self.answers = list(answers)
        self.calls: list[tuple[str, dict | None, tuple]] = []

    def complete(self, prompt, schema=None, images=()):
        self.calls.append((prompt, schema, tuple(images)))
        return LlmResult(self.answers.pop(0), "fake", 1, 1, 1)


def box(name: str, **fields: Any) -> Box:
    return Box(name=name, **fields)


def arrow(start: str, end: str, label: str = "") -> Arrow:
    return Arrow(start=start, end=end, label=label)


def diagram(**over: Any) -> Drawing:
    fields: dict[str, Any] = dict(
        kind="diagram",
        title="The gate",
        boxes=[box("User Goal"), box("Gate", items=["Docs"], group="Tools")],
        arrows=[arrow("User Goal", "Gate")],
    )
    return Drawing(**{**fields, **over})


def tier_list(*items: tuple[str, str, str]) -> Drawing:
    tiers = [TierItem(tier=tier, item=item, reason=reason) for tier, item, reason in items]
    return Drawing(kind="tier_list", title="Models", tiers=tiers)
