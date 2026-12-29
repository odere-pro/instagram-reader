import base64
import mimetypes
import time
from collections.abc import Iterable, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any, Protocol

import httpx
import ollama

from config.settings import MAX_OUTPUT_TOKENS, Settings
from gateway.ports import LlmResult, Provider
from gateway.runlog import LOG
from gateway.shape import CutAnswer, FullContext, fits, says_too_long
from gateway.transport import MODEL_ERRORS, ResponseError

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
RUNAWAY_SPACES = 64
REPEAT_TAIL = 240
REPEAT_UNIT = 40


STATUS_REASONS = {
    401: "the key is not valid",
    402: "the account has no credit",
    403: "the key has no access to the model",
    404: "the model is not found",
    429: "the rate limit is reached",
}
LASTING_STATUSES = frozenset({401, 402, 403, 404})
FINISH_REASONS = {
    "error": "OpenRouter stopped with an error",
    "length": "OpenRouter cut the answer at the token limit",
    "content_filter": "OpenRouter held the answer back",
}


class ProviderError(RuntimeError):
    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class MissingKey(Exception):
    pass


PRIMARY_ERRORS = (*MODEL_ERRORS, ProviderError, RuntimeError, LookupError, ValueError, TypeError)


def status_error(status: int) -> ProviderError:
    reason = STATUS_REASONS.get(status) or ("the provider has an error" if status >= 500 else "")
    text = f"OpenRouter status {status}: {reason}" if reason else f"OpenRouter status {status}"
    return ProviderError(text, status)


def data_url(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


def each_field_required(schema: dict) -> bool:
    parts = [schema, *schema.get("$defs", {}).values()]
    return all(set(part.get("properties", {})) <= set(part.get("required", [])) for part in parts)


def elapsed_ms(start: float) -> int:
    return int((time.perf_counter() - start) * 1000)


def whole_text(choice: dict) -> str:
    fault = FINISH_REASONS.get(choice.get("finish_reason") or "")
    if fault:
        raise ProviderError(fault)
    text = choice["message"]["content"]
    if not isinstance(text, str):
        raise TypeError(type(text).__name__)
    if not text.strip():
        raise ProviderError("OpenRouter gave an empty answer")
    return text


class OpenRouterProvider:
    def __init__(
        self,
        model: str,
        api_key: str,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.model = model
        self._api_key = api_key
        self._transport = transport

    def __repr__(self) -> str:
        return f"OpenRouterProvider(model={self.model!r})"

    def complete(
        self,
        prompt: str,
        schema: dict | None = None,
        images: Sequence[Path] = (),
    ) -> LlmResult:
        content: list[dict] = [{"type": "text", "text": prompt}]
        content += [
            {"type": "image_url", "image_url": {"url": data_url(Path(image))}}
            for image in images
        ]
        body: dict = {
            "model": self.model,
            "temperature": 0,
            "max_tokens": MAX_OUTPUT_TOKENS,
            "messages": [{"role": "user", "content": content}],
        }
        if schema is not None:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": "response",
                    "strict": each_field_required(schema),
                    "schema": schema,
                },
            }
        start = time.perf_counter()
        try:
            with httpx.Client(transport=self._transport, timeout=120) as client:
                response = client.post(
                    OPENROUTER_URL,
                    json=body,
                    headers={"Authorization": f"Bearer {self._api_key}"},
                )
        except httpx.TimeoutException:
            raise ProviderError("OpenRouter did not answer in time") from None
        except httpx.ConnectError:
            raise ProviderError("OpenRouter cannot be reached") from None
        except httpx.HTTPError as error:
            raise ProviderError(
                f"OpenRouter request failed: {type(error).__name__}"
            ) from None
        if not 200 <= response.status_code < 300:
            raise status_error(response.status_code)
        try:
            data = response.json()
            usage = data.get("usage") or {}
            return LlmResult(
                text=whole_text(data["choices"][0]),
                model=self.model,
                input_tokens=int(usage.get("prompt_tokens") or 0),
                output_tokens=int(usage.get("completion_tokens") or 0),
                latency_ms=elapsed_ms(start),
            )
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            raise ProviderError("OpenRouter reply malformed") from None


def is_repeat(text: str) -> bool:
    tail = text[-REPEAT_TAIL:]
    if len(tail) < REPEAT_TAIL:
        return False
    return any(tail[size:] == tail[:-size] for size in range(1, REPEAT_UNIT + 1))


def is_runaway(text: str) -> bool:
    tail = text[-RUNAWAY_SPACES:]
    return (len(tail) == RUNAWAY_SPACES and not tail.strip()) or is_repeat(text)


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
        client = self._client or ollama.Client(timeout=self._timeout_s)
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
