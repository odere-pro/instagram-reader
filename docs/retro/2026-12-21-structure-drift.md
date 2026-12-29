---
description: "Retrospective: why the code drifted from the feature-folder layout, and the countermeasures."
tags: [record, docs]
timestamp: 2026-12-21T00:00:00Z
---

# Retrospective: structure drift

**Bottom line:** the project grew as one flat package because the spec said so and no gate checked the layout. The countermeasures are a gate first, then the layout, then hooks and records.

## Context

The project drifted from the agentic-dev-kit layout. All code was one flat package, `reel2spec` in `src/`, with 20 modules.

All tests were in a root `tests/` folder. No folder had an `AGENTS.md` or a `TODO.md`.

The kit lint, run by hand, gave 5 findings. Each cause below is verified in the repository.

## Causes

1. **The spec said "flat".** `docs/spec.md` put one package `reel2spec` under `src/` and the tests under `tests/`. The `files` column of each row T1 to T20 and each design card named `src/reel2spec/<module>.py` and `tests/test_<module>.py`. Root `AGENTS.md` said one module for each pipeline step. An agent follows the task card, and the card contradicted the house rule. The plan was written before the rule was applied.
2. **A rule with no gate.** There was no `devkit.toml`. `devkit_lints` was not a dev dependency. There was no `make check`. Each acceptance command was only `pytest` and `ruff check`. Thus nothing ran `lint_structure` in 47 commits.
3. **Tool defaults shaped the tree.** The `uv init --package` layout and `testpaths = ["tests"]` put the tests away from the code.
4. **Effort went to the eval bars.** All 47 commits were on one day. Most of them tuned the prompt, from `spec-v4` to `spec-v13`. The structure was never in the definition of done, and no review step checked it.
5. **Unpinned kit.** `.claude/settings.json` pinned no marketplace `ref` and turned on no hook. The rules could change between sessions, and no session-end check ran.
6. **Second symptoms.** `evals/TODO.md` had a free format. `spec.py` had 844 lines and `generator.py` had 526. Model IDs lived in code, but `AGENTS.md` said that they live in `reel2spec.toml`.

## Countermeasures

Gate first, then layout. Each countermeasure answers the cause with the same number.

1. **Spec and cards point at one home.** `docs/spec.md` points at `src/AGENTS.md` for the layout. The task rows and the design cards name the new paths. One fact has one home.
2. **A gate for each rule.** `devkit.toml` and `make check` run the lint, the kit lints, the import contracts, the type check and the tests. `docs/adr/` gives each rule with its gate.
3. **A test proves the package list.** `tests/test_packages.py` checks that each feature is a top-level package, and that the wheel has no tests.
4. **The structure is in the definition of done.** Each task row runs `make check`. The pre-push hook runs it too.
5. **The kit is pinned.** `.claude/settings.json` pins the marketplace `ref` to the commit of `pyproject.toml`. The session-end check is on in `devkit.toml`.
6. **Short modules and one source for model IDs.** Each module has 350 lines or fewer. Model IDs are in `reel2spec.toml`, and a test keeps them out of `src/`. A hash test pins the prompt.

## Follow-up

- The coverage target is 90%. `tests/TODO.md` tracks the gap.
- Read `docs/patterns.md` before you add a pattern.
