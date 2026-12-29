from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from config.fakes import fake_settings
from kernel.models import Segment, Transcript
from transcribe.whisper import transcribe

pytestmark = pytest.mark.req("RS-05")


@dataclass
class FakeSeg:
    start: float
    end: float
    text: str


@dataclass
class FakeInfo:
    language: str


class FakeModel:
    def __init__(self, segments: list[FakeSeg], language: str) -> None:
        self.segments = segments
        self.language = language
        self.calls: list[tuple[str, bool]] = []

    def transcribe(self, path: str, vad_filter: bool) -> tuple[Any, FakeInfo]:
        self.calls.append((path, vad_filter))
        return iter(self.segments), FakeInfo(self.language)


def run(
    segments: list[FakeSeg],
    language: str = "sv",
    name: str = "tiny",
    compute_type: str = "float32",
):
    model = FakeModel(segments, language)
    names: list[tuple[str, str]] = []

    def factory(model_name: str, compute_type: str) -> FakeModel:
        names.append((model_name, compute_type))
        return model

    settings = fake_settings(whisper_model=name, whisper_compute_type=compute_type)
    result = transcribe(Path("a.wav"), settings, factory)
    return result, model, names


SEGMENTS = [FakeSeg(0.0, 1.5, " hello "), FakeSeg(1.5, 3.0, "world\n")]


def test_language_from_model() -> None:
    result, _, _ = run(SEGMENTS, "sv")
    assert isinstance(result, Transcript)
    assert result.language == "sv"


def test_segments_mapped_in_order_and_stripped() -> None:
    result, _, _ = run(SEGMENTS)
    assert result.segments == [
        Segment(start_s=0.0, end_s=1.5, text="hello"),
        Segment(start_s=1.5, end_s=3.0, text="world"),
    ]


def test_vad_filter_true_and_path_passed() -> None:
    _, model, _ = run(SEGMENTS)
    assert model.calls == [("a.wav", True)]


def test_factory_gets_whisper_model_name_and_compute_type() -> None:
    _, _, names = run(SEGMENTS, name="small", compute_type="int8")
    assert names == [("small", "int8")]


@pytest.mark.parametrize("segments", [[], [FakeSeg(0.0, 1.0, "  ")]])
def test_no_speech_gives_no_guessed_language(segments) -> None:
    result, _, _ = run(segments, "en")
    assert result.segments == []
    assert result.language == ""


def test_the_real_factory_loads_a_model_one_time_for_each_name(monkeypatch) -> None:
    import sys
    import types

    from transcribe import whisper as module

    made: list[tuple[str, str]] = []

    class CountingModel:
        def __init__(self, name: str, compute_type: str) -> None:
            made.append((name, compute_type))

    fake = types.ModuleType("faster_whisper")
    fake.__dict__.update(WhisperModel=CountingModel)
    monkeypatch.setitem(sys.modules, "faster_whisper", fake)
    module.default_factory.cache_clear()
    try:
        first = module.default_factory("small-a", "float32")
        assert module.default_factory("small-a", "float32") is first
        module.default_factory("small-b", "float32")
        module.default_factory("small-a", "int8")
        assert made == [("small-a", "float32"), ("small-b", "float32"), ("small-a", "int8")]
    finally:
        module.default_factory.cache_clear()


class DecodeFault(Exception):
    pass


class BrokenModel:
    def transcribe(self, path: str, vad_filter: bool) -> tuple[Any, FakeInfo]:
        raise DecodeFault("no audio stream")


class BrokenStream:
    def transcribe(self, path: str, vad_filter: bool) -> tuple[Any, FakeInfo]:
        def segments():
            yield FakeSeg(0.0, 1.0, "hello")
            raise DecodeFault("cut")

        return segments(), FakeInfo("en")


@pytest.mark.parametrize("model", [BrokenModel(), BrokenStream()])
def test_a_decode_error_becomes_a_transcribe_failure(model) -> None:
    from transcribe.whisper import TranscribeFailed

    settings = fake_settings(whisper_model="tiny")
    with pytest.raises(TranscribeFailed) as caught:
        transcribe(Path("a.wav"), settings, lambda _name, _type: model, lambda: (DecodeFault,))
    assert isinstance(caught.value, RuntimeError)
    assert str(caught.value) == "The speech reader failed: DecodeFault"
    assert isinstance(caught.value.__cause__, DecodeFault)


def test_the_audio_errors_are_the_base_error_of_the_decoder(monkeypatch) -> None:
    import sys
    import types

    from transcribe.whisper import DECODER_ERRORS, audio_errors

    fake = types.ModuleType(DECODER_ERRORS)
    fake.__dict__.update(FFmpegError=DecodeFault)
    monkeypatch.setitem(sys.modules, DECODER_ERRORS, fake)
    assert audio_errors() == (DecodeFault,)


def test_a_model_that_does_not_load_becomes_a_transcribe_failure() -> None:
    from huggingface_hub.errors import CorruptedCacheException, HTTPError, OfflineModeIsEnabled

    from transcribe.whisper import TranscribeFailed

    for fault in (HTTPError("cut"), CorruptedCacheException("x"), OfflineModeIsEnabled("off")):

        def factory(name: str, compute_type: str, fault: Exception = fault):
            raise fault

        with pytest.raises(TranscribeFailed) as caught:
            transcribe(Path("a.wav"), fake_settings(whisper_model="tiny"), factory)
        assert str(caught.value) == f"The speech model tiny did not load: {type(fault).__name__}"
