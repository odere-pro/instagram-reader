import time
from collections.abc import Iterable, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any, Protocol

import ollama

from config.settings import MAX_OUTPUT_TOKENS, Settings
from gateway.openrouter import OpenRouterProvider, ProviderError, elapsed_ms
from gateway.ports import LlmResult, Provider
from gateway.runlog import LOG
from gateway.shape import CutAnswer, FullContext, fits, says_too_long
from gateway.transport import HttpError

RUNAWAY_SPACES = 64
REPEAT_TAIL = 240
REPEAT_UNIT = 40
LIST_TIMEOUT_S = 10.0
LASTING_STATUSES = frozenset({401, 402, 403, 404})
ResponseError = ollama.ResponseError
RequestError = ollama.RequestError
MODEL_ERRORS = (HttpError, ResponseError, RequestError, OSError)


class MissingKey(Exception):
    pass


PRIMARY_ERRORS = (*MODEL_ERRORS, ProviderError, RuntimeError, LookupError, ValueError, TypeError)


def local_client(timeout: float | None = None) -> ollama.Client:
    return ollama.Client(timeout=timeout)


def model_context(name: str) -> int:
    info = local_client(LIST_TIMEOUT_S).show(name).modelinfo or {}
    sizes = [value for key, value in info.items() if key.endswith(".context_length")]
    return int(sizes[0]) if sizes else 0


def pulled_models() -> list[str]:
    return [model.model or "" for model in local_client(LIST_TIMEOUT_S).list().models]


def repeat_size(text: str) -> int:
    tail = text[-REPEAT_TAIL:]
    if len(tail) < REPEAT_TAIL:
        return 0
    sizes = range(1, REPEAT_UNIT + 1)
    return next((size for size in sizes if tail[size:] == tail[:-size]), 0)


def is_runaway(text: str) -> bool:
    tail = text[-RUNAWAY_SPACES:]
    return (len(tail) == RUNAWAY_SPACES and not tail.strip()) or repeat_size(text) > 0


def without_loop(text: str) -> str:
    size = repeat_size(text)
    end = len(text) - REPEAT_TAIL
    while size and end > 0 and text[end - 1] == text[end - 1 + size]:
        end -= 1
    return (text[:end] if size else text).strip()


class ChatClient(Protocol):
    def chat(self, **kwargs: Any) -> Iterable[Any]: ...


def end_fault(tokens_in: int, tokens_out: int, cut: bool, num_ctx: int) -> RuntimeError | None:
    stopped_early = cut and 0 < tokens_out < MAX_OUTPUT_TOKENS
    if stopped_early or tokens_in + tokens_out >= num_ctx:
        return FullContext(num_ctx)
    return CutAnswer(MAX_OUTPUT_TOKENS) if cut else None


class OllamaProvider:
    def __init__(
        self,
        model: str,
        client: ollama.Client | ChatClient | None = None,
        timeout_s: float | None = None,
        *,
        num_ctx: int,
    ) -> None:
        self.model = model
        self.num_ctx = num_ctx
        self._client = client
        self._timeout_s = timeout_s

    def complete(
        self,
        prompt: str,
        schema: dict | None = None,
        images: Sequence[Path] = (),
    ) -> LlmResult:
        client = self._client or local_client(timeout=self._timeout_s)
        message: dict = {"role": "user", "content": prompt}
        if images:
            message["images"] = [str(image) for image in images]
        start = time.perf_counter()
        text = ""
        last: Any = {}
        try:
            for chunk in client.chat(
                model=self.model,
                messages=[message],
                format=schema,
                options={
                    "temperature": 0,
                    "seed": 0,
                    "num_predict": MAX_OUTPUT_TOKENS,
                    "num_ctx": self.num_ctx,
                },
                think=False,
                stream=True,
            ):
                last = chunk
                text += chunk["message"]["content"]
                if is_runaway(text):
                    break
        except ResponseError as error:
            if says_too_long(error):
                raise self.noted(FullContext(self.num_ctx)) from None
            raise
        tokens_in = int(last.get("prompt_eval_count") or 0)
        tokens_out = int(last.get("eval_count") or 0)
        cut = last.get("done_reason") == "length"
        fault = end_fault(tokens_in, tokens_out, cut, self.num_ctx)
        if fault is not None:
            raise self.noted(fault)
        if schema is None and is_runaway(text):
            LOG.warning("the local model repeats its text: the answer ends before the repeat")
            text = without_loop(text)
        return LlmResult(text, self.model, tokens_in, tokens_out, elapsed_ms(start))

    def noted(self, fault: RuntimeError) -> RuntimeError:
        setting = ": set a larger ollama_num_ctx" if isinstance(fault, FullContext) else ""
        LOG.warning("%s%s", fault, setting)
        return fault


class FallbackProvider:
    def __init__(self, primary: Provider, fallback: Provider) -> None:
        self.primary = primary
        self.fallback = fallback
        self.reasons: list[str] = []
        self.lasting = ""

    def new_reel(self) -> None:
        self.reasons = []

    def keep(self, reason: str) -> None:
        if reason not in self.reasons:
            self.reasons.append(reason)

    def note(self, error: Exception) -> None:
        reason = str(error) if isinstance(error, ProviderError) else type(error).__name__
        LOG.warning("a call to OpenRouter failed: %s", reason)
        self.keep(reason)
        if isinstance(error, ProviderError) and error.status in LASTING_STATUSES:
            self.lasting = reason

    def complete(
        self,
        prompt: str,
        schema: dict | None = None,
        images: Sequence[Path] = (),
    ) -> LlmResult:
        if self.lasting:
            self.keep(self.lasting)
        else:
            try:
                result = self.primary.complete(prompt, schema, images)
                if schema is not None and not fits(result.text, schema):
                    raise ProviderError("OpenRouter gave an answer that breaks the schema")
                return result
            except PRIMARY_ERRORS as error:
                self.note(error)
        result = self.fallback.complete(prompt, schema, images)
        return replace(result, degraded=True)


class Recorded:
    def __init__(self, provider: Provider) -> None:
        self.provider = provider
        self.models: list[str] = []
        self.degraded = False
        if isinstance(provider, FallbackProvider):
            provider.new_reel()

    def complete(
        self,
        prompt: str,
        schema: dict | None = None,
        images: Sequence[Path] = (),
    ) -> LlmResult:
        result = self.provider.complete(prompt, schema, images)
        LOG.info(
            "model call: model=%s tokens_in=%d tokens_out=%d ms=%d fallback=%s",
            result.model,
            result.input_tokens,
            result.output_tokens,
            result.latency_ms,
            result.degraded,
        )
        if result.model not in self.models:
            self.models.append(result.model)
        self.degraded = self.degraded or result.degraded
        return result

    @property
    def fallback_reasons(self) -> list[str]:
        return list(getattr(self.provider, "reasons", []))


def build_provider(settings: Settings, openrouter: bool = False) -> Provider:
    local_provider = OllamaProvider(
        settings.ollama_model,
        timeout_s=settings.ollama_timeout_s,
        num_ctx=settings.ollama_num_ctx,
    )
    if not openrouter:
        return local_provider
    key = (
        settings.openrouter_api_key.get_secret_value()
        if settings.openrouter_api_key is not None
        else ""
    )
    if not key:
        raise MissingKey("no OpenRouter key")
    return FallbackProvider(
        OpenRouterProvider(settings.openrouter_model, key), local_provider
    )
