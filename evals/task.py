import asyncio
import os
import time
from collections.abc import Callable
from dataclasses import replace
from threading import Event

from devkit_evals.calls import CallStat, Traced
from devkit_evals.cases import Case
from devkit_evals.chain import ChainExhausted, run_chain
from devkit_evals.selection import Selection

from config.settings import load_settings
from evals.stopping import StoppingClient, go_on
from evals.support import Answer
from gateway.llm import OllamaProvider
from gateway.openrouter import OpenRouterProvider
from gateway.ports import LlmResult, Provider
from kernel.models import Evidence
from spec.extract import extract_spec
from spec.ground import ground_spec
from spec.prompt import PROMPT_VERSION

__all__ = ["PROMPT_VERSION", "default_provider", "run", "with_time"]

KEY_VARIABLE = "OPENROUTER_API_KEY"
SINGLE_MODEL_TOTAL_S = 240.0

ProviderFactory = Callable[[str], Provider]


def default_provider(
    ref: str, stop: Event | None = None, limit_s: float = SINGLE_MODEL_TOTAL_S
) -> Provider:
    if "/" not in ref:
        client = StoppingClient(stop or Event(), limit_s)
        return OllamaProvider(ref, client, num_ctx=load_settings().ollama_num_ctx)
    return OpenRouterProvider(ref, os.environ.get(KEY_VARIABLE, ""))


class Recording:
    def __init__(self, provider: Provider, stop: Event) -> None:
        self.provider = provider
        self.stop = stop
        self.results: list[LlmResult] = []

    def complete(self, prompt, schema=None, images=()) -> LlmResult:
        go_on(self.stop)
        result = self.provider.complete(prompt, schema, images)
        self.results.append(result)
        return result


def with_time(selection: Selection) -> Selection:
    if selection.chain is not None:
        return selection
    return replace(selection, total_s=SINGLE_MODEL_TOTAL_S)


def stats(results: list[LlmResult]) -> tuple[CallStat, ...]:
    return tuple(
        CallStat(r.model, r.input_tokens, r.output_tokens, r.latency_ms) for r in results
    )


async def run(
    case: Case, selection: Selection, build: ProviderFactory | None = None
) -> Traced:
    evidence = Evidence(text=case.input["evidence"], tags=list(case.input["tags"]))

    async def call(ref: str, limit_s: float) -> Traced:
        stop = Event()
        provider = build(ref) if build else default_provider(ref, stop, limit_s)
        recording = Recording(provider, stop)
        try:
            answer = await asyncio.to_thread(extract_spec, evidence, recording)
        finally:
            stop.set()
        spec, _ = ground_spec(answer, evidence)
        scored = Answer(
            spec=spec, raw_facts=answer.facts, first_model=ref == selection.refs[0]
        )
        return Traced(scored.model_dump_json(), stats(recording.results))

    try:
        return await run_chain(with_time(selection), call, time.monotonic)
    except ChainExhausted:
        return Traced("")
