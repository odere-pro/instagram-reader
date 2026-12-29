import sys
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError

from cli.errors import Problem, first_line
from gateway.llm import Recorded
from gateway.runlog import HIDDEN, LOG
from pipeline.service import fallback_text


class Progress:
    def __init__(self, total: int, label: str = "") -> None:
        self.total = total
        self.label = label
        self.number = 0
        self.title = ""
        self.open = False
        self.started = 0.0

    def start(self, title: str) -> None:
        self.number += 1
        self.title = title
        self.open = True
        self.started = time.perf_counter()
        print(
            f"{self.label}[{self.number}/{self.total}] {title} ... ",
            end="",
            file=sys.stderr,
            flush=True,
        )

    def finish(self, result: str) -> None:
        elapsed = time.perf_counter() - self.started
        self.open = False
        print(f"{result} ({elapsed:.1f} s)", file=sys.stderr, flush=True)
        LOG.info(
            "step %d/%d %s: %s (%.1f s)", self.number, self.total, self.title, result, elapsed
        )

    def fail(self) -> None:
        if self.open:
            self.open = False
            print("failed", file=sys.stderr, flush=True)


@dataclass(frozen=True)
class Outcome:
    reel: str
    code: int
    detail: str


def hidden(text: str, secrets: Sequence[str]) -> str:
    for secret in secrets:
        text = text.replace(secret, HIDDEN)
    return text


def show(head: str, problem: Problem, log_path: Path | None, secrets: Sequence[str] = ()) -> None:
    lines = [f"reel2spec: {head}", f"  Cause: {problem.cause}", f"  Fix:   {problem.fix}"]
    if log_path is not None:
        lines.append(f"  Log:   {log_path}")
    print(hidden("\n".join(lines), secrets), file=sys.stderr)


def settings_text(error: ValueError) -> str:
    if isinstance(error, ValidationError):
        return "; ".join(
            f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}"
            for item in error.errors(include_input=False, include_url=False)
        )
    return first_line(error)


def warn_of_fallback(provider: Recorded) -> None:
    if not (provider.degraded or provider.fallback_reasons):
        return
    end = "answered" if provider.degraded else "gave no answer"
    text = f"OpenRouter failed: {fallback_text(provider)}. The local model {end}."
    LOG.warning(text)
    print(f"Warning: {text}", file=sys.stderr)


def summary(outcomes: list[Outcome]) -> str:
    done = sum(outcome.code == 0 for outcome in outcomes)
    rows = [
        f"{'ok' if outcome.code == 0 else 'failed':<8}{outcome.reel}  {outcome.detail}"
        for outcome in outcomes
    ]
    return "\n".join([f"Summary: {done} of {len(outcomes)} Reels done.", *rows])
