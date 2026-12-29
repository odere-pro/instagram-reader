---
description: "The shared models and the quiet helper that each feature uses."
tags: [agents, kernel]
timestamp: 2026-12-21T00:00:00Z
---

# kernel

**Bottom line:** `kernel` holds the strict data models of the pipeline and one helper that hides native noise. It imports no other feature.

## Why

Each step passes data to the next step. One set of models keeps the steps in line. It serves RS-22 and RS-23.

## How

| File | What it holds |
|---|---|
| `models.py` | The strict models: `ReelInfo`, `Segment`, `Transcript`, `OcrLine`, `Evidence`, `Entity`, `Claim`, `Term`, `Step`, `Insight`, `FlowStep`, `Link` and `Example` |
| `codes.py` | `Code`: the closed set of end states `OK`, `STEP_FAILED`, `LOGIN_WALL` and `BAD_SETUP` |
| `quiet.py` | `native_noise_hidden`: hides the noise that native libraries print |
| `untrusted.py` | `without_block_tags` and `one_line`: the cleaner of each untrusted text in a prompt. `comment_key`: the text that two repeated comments share |
| `ending.py` | `in_end_part`: the last quarter of the frames |
| `tiers.py` | `TIER_NAME`: the one pattern of a tier name, for the table rule and the drawing rule. `are_options`: a list of choices A, B and C that is no ranking |
| `ports.py` | `Clock`: the port of the time |
| `fakes.py` | `FixedClock`: the fake of `Clock` |
| `clock.py` | `SystemClock`: the real `Clock` |
| `__init__.py` | The package marker |
| `tests/` | The tests of this feature, listed under "Tests" |

- **Rules:** Import no other feature. Each model forbids extra keys.
- **Run:** `uv run pytest src/kernel -q`: runs the tests of this feature.
- **Map:** [src/AGENTS.md](../AGENTS.md) holds the feature map and the imports.

### Tests

| File | What it proves |
|---|---|
| `test_clock_contract.py` | One contract test that runs on `FixedClock` and `SystemClock` |
| `test_untrusted.py` | Tests of the comment key |
| `test_models.py` | Tests of the models |
| `test_quiet.py` | Tests of the noise helper |
| `test_codes.py` | Tests of the codes |
| `test_tiers.py` | Tests of the tier name pattern |
