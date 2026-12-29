---
description: "The cross-feature tests: the docs, the Makefile and the package layout."
tags: [agents, tests]
timestamp: 2026-12-21T00:00:00Z
---

# tests

**Bottom line:** `tests/` holds the tests that cover more than one feature. The tests of one feature live in `src/<feature>/tests/`.

## Why

A check of the docs, the Makefile or the package layout belongs to no single feature. These tests run offline.

## How

| File | What it holds |
|---|---|
| `test_boundaries.py` | Tests of the ports, the one model door, the environment reads and the model IDs |
| `test_docs.py` | Tests of the README, the skill, the root `AGENTS.md`, the spec and the task cards |
| `test_makefile.py` | Tests of the Makefile targets |
| `test_patterns_doc.py` | Test that each code ref `path::name` of `docs/patterns.md` resolves |
| `module_coverage.py` | The gate of RS-32: each module has 90% line coverage or more |
| `test_module_coverage.py` | Tests of that gate |
| `test_packages.py` | Tests that each feature is a top-level package |

- **Rules:** use no network and no model API. Add a feature test to its own folder. Each test has one `pytest.mark.req("RS-xx")` mark. `pytest` blocks sockets. A test that runs a real tool has the mark `real_tool` and runs only with `-m real_tool`.
- **Run:** `uv run pytest -q tests`: runs these tests.
