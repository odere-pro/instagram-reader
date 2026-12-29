from typing import Any

from config.settings import Settings

FAKE_MODELS: dict[str, str] = {
    "openrouter_model": "fake/router-1",
    "ollama_model": "fake-local:1",
    "whisper_model": "fake-whisper",
    "whisper_compute_type": "float32",
}
FAKE_MODEL_LINES = "".join(f'{key} = "{value}"\n' for key, value in FAKE_MODELS.items())


def fake_settings(**changes: Any) -> Settings:
    return Settings(**{**FAKE_MODELS, **changes})
