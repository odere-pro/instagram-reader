---
description: "The settings of the app and the rules that read them from a file and the environment."
tags: [agents, config]
timestamp: 2026-12-21T00:00:00Z
---

# config

**Bottom line:** `config` builds `Settings` from `reel2spec.toml` and the environment. It imports no other feature.

## Why

One place reads the settings, so no other feature reads the environment. A key is named, never printed.

## How

| File | What it holds |
|---|---|
| `settings.py` | `Settings`, `load_settings`, `read_file`, `read_env_file`, `key_source` and the error `UnreadableFile` |
| `fakes.py` | `fake_settings` and the fake model IDs for tests |
| `__init__.py` | The package marker |
| `tests/` | The tests of this feature, listed under "Tests" |

- **Rules:** Never print or store a key or a cookie. Name the variable only. The 3 model IDs live in `reel2spec.toml` at the repo root. A missing model key is a setup error, never a default.
- **Run:** `uv run pytest src/config -q`: runs the tests of this feature.
- **Map:** [src/AGENTS.md](../AGENTS.md) holds the feature map and the imports.

### Tests

| File | What it proves |
|---|---|
| `test_settings.py` | Tests of the settings |
