from collections.abc import Sequence
from pathlib import Path
from typing import Any

from gateway.ports import LlmResult

FAKE_MODEL = "fake-model"


class FakeProvider:
    def __init__(self, answers: Sequence[str | LlmResult | Exception]) -> None:
        self.answers = list(answers)
        self.calls: list[dict[str, Any]] = []

    def complete(
        self,
        prompt: str,
        schema: dict | None = None,
        images: Sequence[Path] = (),
    ) -> LlmResult:
        self.calls.append({"prompt": prompt, "schema": schema, "images": list(images)})
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, LlmResult):
            return answer
        return LlmResult(
            text=answer, model=FAKE_MODEL, input_tokens=0, output_tokens=0, latency_ms=0
        )
