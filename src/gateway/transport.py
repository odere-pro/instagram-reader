import httpx
import ollama

ConnectError = httpx.ConnectError
TimeoutException = httpx.TimeoutException
HttpError = httpx.HTTPError
ResponseError = ollama.ResponseError
RequestError = ollama.RequestError
MODEL_ERRORS = (HttpError, ResponseError, RequestError, OSError)
LIST_TIMEOUT_S = 10.0


def model_context(name: str) -> int:
    info = ollama.Client(timeout=LIST_TIMEOUT_S).show(name).modelinfo or {}
    sizes = [value for key, value in info.items() if key.endswith(".context_length")]
    return int(sizes[0]) if sizes else 0


def pulled_models() -> list[str]:
    client = ollama.Client(timeout=LIST_TIMEOUT_S)
    return [model.model or "" for model in client.list().models]
