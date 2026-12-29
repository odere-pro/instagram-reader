from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class LlmResult:
    text: str
    model: str
    input_tokens: int
    output_tokens: int
    latency_ms: int
    degraded: bool = False


@runtime_checkable
class Provider(Protocol):
    def complete(
        self,
        prompt: str,
        schema: dict | None = None,
        images: Sequence[Path] = (),
    ) -> LlmResult: ...
