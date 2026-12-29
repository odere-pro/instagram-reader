---
description: "The on-screen text step: the frames to clean text lines."
tags: [agents, ocr]
timestamp: 2026-12-21T00:00:00Z
---

# ocr

**Bottom line:** `ocr` reads the text on the frames and gives `OcrLine` items. It drops subtitles and repeated scenes.

## Why

Text on screen holds names, links and steps that the speech does not say.

## How

| File | What it holds |
|---|---|
| `read.py` | `read_frames` and `without_subtitles`, with the table and row rules. `guarded` and `loaded` change an engine error to `OcrFailed`, a `RuntimeError` |
| `scenes.py` | `infographic_frames`: one full frame for each infographic. It uses the saved text of each frame, so no frame is read two times |
| `__init__.py` | The package marker |
| `tests/` | The tests of this feature, listed under "Tests" |

- **Models:** The OCR step uses only the official bundled RapidOCR models. They read Latin and Chinese text. Cyrillic on-screen text is out of scope.
- **Rules:** A test never loads an OCR engine. Inject a fake engine.
- **Run:** `uv run pytest src/ocr -q`: runs the tests of this feature.
- **Map:** [src/AGENTS.md](../AGENTS.md) holds the feature map and the imports.

### Tests

| File | What it proves |
|---|---|
| `test_read.py` | Tests with a fake engine |
| `test_rows.py` | Tests of the scrolling list, the signs and the whole words of a subtitle |
| `test_scenes.py` | Tests of the choice of the infographic frames |
| `test_engine.py` | Tests of the engine errors, the near rows and the end card |
