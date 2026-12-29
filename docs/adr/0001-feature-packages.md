---
description: "The decision that each feature is a top-level package in src, with its tests and docs. Imports go one way."
tags: [adr, docs]
timestamp: 2026-12-21T00:00:00Z
---

# ADR 0001: one top-level package per feature

**Bottom line:** each feature is a top-level Python package in `src/<feature>/`. Its tests and docs are in the same folder. An import goes only in the allowed direction. `make check` stops a change that breaks the layout.

| Field | Value |
|---|---|
| Status | Accepted |
| Date | 2026-12-21 |
| Requirement | RS-22, RS-23, RS-27 |
| Source | `pyproject.toml`, `src/AGENTS.md`, `devkit.toml`, `Makefile` |

## Context

The first build put all code in one flat package, `reel2spec` in `src/`, with 20 modules. The tests were in a root `tests/` folder. No folder had an `AGENTS.md` or a `TODO.md`. No gate checked the layout, so the flat layout stayed. The retrospective is in `docs/retro/2026-12-21-structure-drift.md`.

## Options

1. **One flat package.** Simple, but one change touches many modules and the rules have no folder to live in.
2. **One top-level package for each feature, with its tests beside the code.** One feature is one folder. The import names are short, for example `from gateway.llm import call`.
3. **One top-level package for each feature, with a root tests folder.** The code of a feature is in one place, but its tests are in another place.

## Decision

Option 2.

- Each folder under `src/` is a top-level package. `pyproject.toml` lists each folder in the `packages` of the wheel target.
- The command is `reel2spec <reel>`. `pyproject.toml` maps it to `cli.main:main`.
- The tests of a feature are in `src/<feature>/tests/`. A test that covers more than one feature is in `tests/`.
- Each feature folder holds an `AGENTS.md` and a `TODO.md`.
- `pipeline` is the composition root. Only `cli` imports it.
- Imports are absolute. `kernel` imports no feature. No feature imports `cli`.

## Consequences

- A feature name shares one namespace with the installed packages. `tests/test_packages.py` checks that no name hides an installed module.
- A new feature needs its folder docs, a row in `src/AGENTS.md` and an entry in the `packages` list, in the same change.
- Run the command from the repository root, so that `reel2spec.toml` loads.

## Enforcement

| Rule | Gate | Fails when |
|---|---|---|
| Each feature is a top-level package | `tests/test_packages.py` in `make test` | A feature is not a package, or the wheel list differs from the folders |
| Each feature folder has its docs | `make lint-structure` | A feature folder has no `AGENTS.md` or no `TODO.md` |
| The import direction | `make lint-layers`, the `import-linter` contracts in `pyproject.toml` | Only `cli` may import `pipeline`. A feature imports `cli`. `kernel` imports a feature. A core feature imports `pipeline`, `cli` or a gateway adapter |
| Each module is short and simple | `make lint-size`, `make lint-code` and `make lint` | A module has more than 350 lines, a function has a complexity above 10, or code has a comment |
| The kit is pinned | `tests/test_docs.py` in `make test` | The pinned commit differs between `pyproject.toml`, `docs/spec.md` and `.claude/settings.json` |

**Reviewer checks:** the reviewer checks that a new feature is in the right place of the import map. No gate decides that.
