---
description: "The composition root: the run of the steps for one Reel."
tags: [agents, pipeline]
timestamp: 2026-12-21T00:00:00Z
---

# pipeline

**Bottom line:** `pipeline` runs the steps for one Reel and writes the files in `specs/`. It imports no `cli` module.

## Why

The run of the steps is the one place that knows the call order. A folder of its own lets `cli` stay thin and lets a test run the steps with fakes. It serves RS-24.

## How

| File | What it holds |
|---|---|
| `service.py` | `run`, `Steps`, `Reporter`, `card_frames`, `about_kept`, `FALLBACK_NOTE` and `fallback_text` |
| `files.py` | `image_names` and `write_files`: the files in `specs/`. A new file replaces the earlier one only after each file of the run is written |
| `__init__.py` | The package marker |
| `fakes.py` | The sample spec, the fake steps and the events for the tests |
| `tests/` | The tests of this feature, listed under "Tests" |

- **End card:** `read_frames` drops repeats, so `card_frames` reads each frame alone to find each frame of the card. The text reader keeps its results, so no frame is read again.
- **Rules:** Only `cli` imports `pipeline`. `pipeline` reports progress through the `Reporter` protocol, so it needs no `cli` code. The output files follow RS-12 and RS-36.
- **Run:** `uv run pytest src/pipeline -q`: runs the tests of this feature.
- **Map:** [src/AGENTS.md](../AGENTS.md) holds the feature map and the imports.

### Tests

| File | What it proves |
|---|---|
| `test_end_to_end.py` | One run with the real steps. Only the download, `ffmpeg`, the speech model, the text reader and the model are fakes |
| `test_files.py` | Tests of the files: a failed run keeps the earlier spec and its screenshots |
| `test_service.py` | Tests of the run and of the import rules |
| `test_service_cases.py` | Tests of the infographics, a failed render and a Reel with no sound |
