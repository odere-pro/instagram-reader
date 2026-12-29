---
description: "The render step: the spec to a Markdown file."
tags: [agents, render]
timestamp: 2026-12-21T00:00:00Z
---

# render

**Bottom line:** `render` turns a spec into the text of `specs/<id>.md`.

## Why

A person reads the Markdown file. The JSON file stays the source of truth.

## How

| File | What it holds |
|---|---|
| `markdown.py` | The Markdown renderer of a spec, with one helper for each section |
| `figures.py` | The screenshot, the Mermaid diagram and the table of each infographic |
| `insights.py` | The tier table, the group table and the bullets of the insights |
| `tables.py` | The table writer and the escape of the source text |
| `__init__.py` | The package marker |
| `fakes.py` | The spec, the info and the helpers for the tests |
| `tests/` | The tests of this feature, listed under "Tests" |

- **Rules:** The output must not change without a test change.
- **Tiers:** `TIER_NAME` in `insights.py` and in `visuals/check.py` must be equal. The tests of both files hold the same `RANKED` list.
- **Options:** `A: with the cache` and `B: with no cache` are options. The letter S, a sign, the word `tier` or `rank`, or a gap in the letters makes a ranking.
- **First words of a line:** `opening` escapes a code fence and a heading. An open fence hides each section below it.
- **Language:** With 0 segments of speech, the section Source marks the language as a guess.
- **Run:** `uv run pytest src/render -q`: runs the tests of this feature.
- **Map:** [src/AGENTS.md](../AGENTS.md) holds the feature map and the imports.

### Tests

| File | What it proves |
|---|---|
| `test_figures.py` | Tests of the infographics |
| `test_insights.py` | Tests of the tier table and of the options |
| `test_markdown.py` | Tests of the headings and the first sections |
| `test_markdown_sections.py` | Tests of the flow, the claims and the last sections |
| `test_tables.py` | Tests of the escape: no link, no image and no new row from the source text |
