from collections.abc import Callable
from functools import cache
from importlib import import_module
from pathlib import Path
from typing import Any

from config.settings import Settings
from kernel.models import Segment, Transcript
from kernel.quiet import native_noise_hidden

DECODER_ERRORS = "av.error"
HUB_ERRORS = "huggingface_hub.errors"


@cache
def default_factory(name: str, compute_type: str) -> Any:
    with native_noise_hidden():
        from faster_whisper import WhisperModel

        return WhisperModel(name, compute_type=compute_type)


class TranscribeFailed(RuntimeError):
    pass


def audio_errors() -> tuple[type[Exception], ...]:
    return (import_module(DECODER_ERRORS).FFmpegError,)


def load_errors() -> tuple[type[Exception], ...]:
    named = vars(import_module(HUB_ERRORS)).values()
    hub = [v for v in named if isinstance(v, type) and issubclass(v, Exception)]
    return (OSError, RuntimeError, ValueError, *hub)


def transcribe(
    audio: Path,
    settings: Settings,
    model_factory: Callable[[str, str], Any] | None = None,
    errors: Callable[[], tuple[type[Exception], ...]] = audio_errors,
) -> Transcript:
    factory = default_factory if model_factory is None else model_factory
    try:
        model = factory(settings.whisper_model, settings.whisper_compute_type)
    except load_errors() as error:
        raise TranscribeFailed(
            f"The speech model {settings.whisper_model} did not load: {type(error).__name__}"
        ) from error
    try:
        raw_segments, info = model.transcribe(str(audio), vad_filter=True)
        segments = [
            Segment(start_s=seg.start, end_s=seg.end, text=seg.text.strip())
            for seg in raw_segments
            if seg.text.strip()
        ]
    except errors() as error:
        raise TranscribeFailed(f"The speech reader failed: {type(error).__name__}") from error
    return Transcript(language=info.language if segments else "", segments=segments)
