---
description: "The speech step: the audio to a timed transcript with Whisper."
tags: [agents, transcribe]
timestamp: 2026-12-21T00:00:00Z
---

# transcribe

**Bottom line:** `transcribe` turns the audio into a `Transcript` with timed segments.

## Why

The speech is the main evidence of a Reel. The step needs the settings and the models of `kernel`.

## How

| File | What it holds |
|---|---|
| `whisper.py` | `transcribe` and `default_factory`, which loads the Whisper model. A decode error or a load error becomes `TranscribeFailed`, a `RuntimeError` |
| `__init__.py` | The package marker |
| `tests/` | The tests of this feature, listed under "Tests" |

- **No speech:** Whisper guesses a language also when it hears no speech. `transcribe` then gives an empty language, and it drops each segment with no text.
- **Rules:** A test never loads a model. Inject a fake factory. The factory takes the model name and the compute type from `reel2spec.toml`.
- **Compute type:** `whisper_compute_type = "float32"`. The ingest eval ran twice for each type with `large-v3-turbo`, and each run gave the same result. `float32` gives `asr_word_recall` 0.917 (bar 0.90, pass), `ocr_text_recall` 1.0, `invented_words` 0 and a wall time of 94 s and 42 s. `int8` gives `asr_word_recall` 0.875 (fail, one Ukrainian word missed). Its wall time is 103 s and 72 s, with about 2.8 times more CPU time. So `int8` is not faster here and it fails the bar.
- **Run:** `uv run pytest src/transcribe -q`: runs the tests of this feature.
- **Map:** [src/AGENTS.md](../AGENTS.md) holds the feature map and the imports.

### Tests

| File | What it proves |
|---|---|
| `test_whisper.py` | Tests with a fake model |
