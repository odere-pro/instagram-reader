import base64
import mimetypes
import time
from collections.abc import Sequence
from pathlib import Path

import httpx

from config.settings import MAX_OUTPUT_TOKENS
from gateway.ports import LlmResult

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

DATA_POLICY = {"data_collection": "deny", "zdr": True}
STATUS_REASONS = {
    401: "the key is not valid",
    402: "the account has no credit",
    403: "the key has no access to the model",
    404: "the model is not found, or each provider of it keeps the data",
    429: "the rate limit is reached",
}
FINISH_REASONS = {
    "error": "OpenRouter stopped with an error",
    "length": "OpenRouter cut the answer at the token limit",
    "content_filter": "OpenRouter held the answer back",
}


class ProviderError(RuntimeError):
    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


def status_error(status: int) -> ProviderError:
    reason = STATUS_REASONS.get(status) or ("the provider has an error" if status >= 500 else "")
    text = f"OpenRouter status {status}: {reason}" if reason else f"OpenRouter status {status}"
    return ProviderError(text, status)


def data_url(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


def schema_parts(schema: dict) -> list[dict]:
    return [schema, *schema.get("$defs", {}).values()]


def each_field_required(schema: dict) -> bool:
    return all(
        set(part.get("properties", {})) <= set(part.get("required", []))
        for part in schema_parts(schema)
    )


def is_closed(schema: dict) -> bool:
    objects = [part for part in schema_parts(schema) if part.get("type") == "object"]
    return all(part.get("additionalProperties") is False for part in objects)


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
            "provider": DATA_POLICY,
        }
        if schema is not None:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": "response",
                    "strict": each_field_required(schema) and is_closed(schema),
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
