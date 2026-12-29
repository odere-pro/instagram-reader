---
description: "Map of the source folders: one package for each feature, the call order of one run and the import rules."
tags: [agents, src]
timestamp: 2026-12-21T00:00:00Z
---

# src

**Bottom line:** `src/` holds one top-level Python package for each feature. Each package holds its code, its tests and its docs.

## Why

A small folder for each feature keeps each change local and each rule easy to find. It serves RS-22 and RS-23.

## How

| Feature | Holds | Imports |
|---|---|---|
| `kernel` | The strict models and the noise helper | none |
| `config` | The settings from the file and the environment | none |
| `fetch` | The Reel link, the Reel ID and the download | `config`, `kernel` |
| `media` | The audio, the frames and the duration, with `ffmpeg` | none |
| `transcribe` | The audio to a timed transcript | `config`, `kernel` |
| `ocr` | The frames to clean text lines | `kernel` |
| `gateway` | The one door to a model: providers, fallback and run log | `config` |
| `vision` | The choice of frames and their descriptions | `gateway`, `kernel` |
| `visuals` | The infographic frames to checked drawings | `gateway`, `kernel`, `spec` |
| `evidence` | The tagged evidence pack | `kernel` |
| `spec` | The prompts, the model calls that write the spec and the clean-up | `gateway`, `kernel` |
| `render` | The spec to Markdown | `kernel` |
| `pipeline` | The run of the steps for one Reel | `config`, `evidence`, `fetch`, `gateway`, `kernel`, `media`, `ocr`, `render`, `spec`, `transcribe`, `vision`, `visuals` |
| `cli` | The command `reel2spec`, the messages, the exit codes and the doctor | `config`, `fetch`, `gateway`, `kernel`, `pipeline`, `spec` |

- **Call order of one run:** `fetch`, `media`, then `transcribe`, `ocr` and `vision`. Then `evidence`, `visuals`, `spec` and `render`. `pipeline` runs the steps and `cli` calls `pipeline`.
- **Import rules:** use absolute imports only, for example `from fetch.download import fetch_reel`. No feature imports `cli`. Only `cli` imports `pipeline`. `kernel` and `config` import no other feature.
- **Run:** `uv run pytest -q`: runs the tests of all features.
- **Tests:** each feature keeps its tests in `src/<feature>/tests/`. `tests/test_packages.py` proves that each feature is a top-level package.
- **Open items:** each feature has a `TODO.md`. [src/TODO.md](TODO.md) holds the items of the whole folder.

### Add a feature

1. Run `uv run python -m devkit_context new-feature src/<feature> --description "<one sentence>." --req <ID>`. Or write the same shape by hand.
2. Add `__init__.py` and `tests/test_*.py`.
3. Add `"src/<feature>"` to the `packages` list in `pyproject.toml`.
4. Add a row to the map in this file.
5. Run `uv run python -m devkit_lints.lint_structure`. It must print 0 problems.
