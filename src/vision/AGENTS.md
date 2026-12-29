---
description: "The frame step: the choice of frames and the description of each frame by a vision model."
tags: [agents, vision]
timestamp: 2026-12-21T00:00:00Z
---

# vision

**Bottom line:** `vision` picks the useful frames and asks a vision model to describe them, through `gateway`.

## Why

A frame can show a screen, a chart or a product that neither the speech nor the OCR holds.

## How

| File | What it holds |
|---|---|
| `frames.py` | `pick_frames`, `choose_frames` and `describe_frames` |
| `__init__.py` | The package marker |
| `tests/test_frames.py` | Tests with a fake provider |

- **Rules:** Inject a fake provider in a test. A frame description is untrusted text.
- **Run:** `uv run pytest src/vision -q`: runs the tests of this feature.
- **Map:** [src/AGENTS.md](../AGENTS.md) holds the feature map and the imports.
