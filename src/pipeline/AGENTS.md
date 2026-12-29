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
| `files.py` | `save_images` and `write_files`: the files in `specs/` |
| `__init__.py` | The package marker |
| `tests/test_end_to_end.py` | One run with the real steps. Only the download, `ffmpeg`, the speech model, the text reader and the model are fakes |
| `tests/test_service.py` | Tests of the run and of the import rules |

- **End card:** `read_frames` drops repeats, so `card_frames` reads each frame alone to find each frame of the card. The text reader keeps its results, so no frame is read again.
- **Rules:** Only `cli` imports `pipeline`. `pipeline` reports progress through the `Reporter` protocol, so it needs no `cli` code. The output files follow RS-12 and RS-36.
- **Run:** `uv run pytest src/pipeline -q`: runs the tests of this feature.
- **Map:** [src/AGENTS.md](../AGENTS.md) holds the feature map and the imports.
