---
description: "The command reel2spec: the arguments, the run of the steps, the messages, the exit codes and the doctor."
tags: [agents, cli]
timestamp: 2026-12-21T00:00:00Z
---

# cli

**Bottom line:** `cli` runs the pipeline for each Reel and maps each failure to the exit code 0, 1, 2 or 3.

## Why

The command is the one entry point. It shows a plain cause and a fix, and never a stack trace or a key.

## How

| File | What it holds |
|---|---|
| `main.py` | `build_parser`, `run_reel` and `main`: the arguments and the calls to `pipeline.service.run` |
| `errors.py` | `explain`: the plain cause and the fix of each failure |
| `exits.py` | `EXIT_CODES`, `code_of` and `exit_code`: each closed `Code` and its exit code |
| `report.py` | `Progress`, `Outcome` and `summary`: the messages of a run |
| `doctor.py` | `main`: the check of the tools, the local model and the settings |
| `__init__.py` | The package marker |
| `fakes.py` | `Recorder`, the sample spec and the helpers for the tests |
| `tests/` | The tests of this feature, listed under "Tests" |

- **ID with a dash:** `with_reel_links` changes an ID such as `-Ab3_x-9Zq1` to its link before the parser reads it. An ID that starts with 2 dashes stays a flag, because a wrong flag looks the same. Give its link.
- **Rules:** Keep the exit codes 0, 1, 2 and 3. Never print a key or a cookie.
- **Run:** `uv run pytest src/cli -q`: runs the tests of this feature.
- **Map:** [src/AGENTS.md](../AGENTS.md) holds the feature map and the imports.

### Tests

| File | What it proves |
|---|---|
| `conftest.py` | The `project` fixture |
| `test_main.py` | Tests of the steps, the flags and the errors |
| `test_main_output.py` | Tests of the files, the stats and the log |
| `test_main_list.py` | Tests of a list of Reels and the provider choice |
| `test_main_messages.py` | Tests of the warnings, the media line, `--verbose` and an ID that starts with a dash |
| `test_errors.py` | Tests of the causes and the fixes |
| `test_fetch_causes.py` | Tests of the cause of each download error |
| `test_exits.py` | Tests of the codes and the exit codes |
| `test_doctor.py` | Tests of the doctor |
| `test_bad_input.py` | Tests of a bad path, a remote model host and a key in an error text |
