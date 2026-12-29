---
description: "The design patterns of reel2spec: where each one is in the code, its decision record and its gate."
tags: [design, docs]
timestamp: 2026-12-21T00:00:00Z
---

# Patterns

**Bottom line:** reel2spec uses 6 named patterns. The table gives the code, the decision record and the gate of each pattern. Before you change a pattern, read its row. Then extend the pattern in the same place and keep its gate green.

| Field | Value |
|---|---|
| Input | `src/AGENTS.md`, the decision records in `docs/adr/` |
| Gate | `tests/test_patterns_doc.py::test_each_code_ref_resolves` |

## Pattern map

Each code cell has the form `path::name`. The gate in `make test` fails when a path or a name does not exist. Thus a rename in the code must also change this file.

| Pattern | Why | Code | Decision | Gate |
|---|---|---|---|---|
| Composition root | One flow runs each Reel, so the command and the tests use the same steps | `src/pipeline/service.py::run` | [ADR 0001](adr/0001-feature-packages.md) | The import contracts in `pyproject.toml` |
| Ports and fakes | A test gives a fake for each outside call, so a test uses no network and no tool | `src/kernel/ports.py::Clock`, `src/kernel/fakes.py::FixedClock`, `src/gateway/ports.py::Provider`, `src/gateway/fakes.py::FakeProvider`, `src/fetch/ports.py::Downloader`, `src/media/ports.py::Runner` | [ADR 0002](adr/0002-ports-codes-and-config-at-the-boundary.md) | `tests/test_boundaries.py::test_each_port_file_holds_narrow_protocols` |
| One model door | Each model call goes through one place, so the fallback and the run log apply to all | `src/gateway/ports.py::Provider` | [ADR 0002](adr/0002-ports-codes-and-config-at-the-boundary.md) | `tests/test_boundaries.py::test_only_gateway_imports_httpx_or_ollama` |
| Closed codes | Each error has one code, so one exit code answers each error | `src/kernel/codes.py::Code`, `src/cli/exits.py::EXIT_CODES` | [ADR 0002](adr/0002-ports-codes-and-config-at-the-boundary.md) | `src/cli/tests/test_exits.py::test_each_code_maps_once_to_one_exit_code` |
| Configuration at the boundary | Only the edge reads the environment and the file, so the core gets values and stays easy to test | `src/config/settings.py::load_settings`, `src/config/settings.py::Settings` | [ADR 0002](adr/0002-ports-codes-and-config-at-the-boundary.md) | `tests/test_boundaries.py::test_only_config_and_cli_read_the_environment` |
| Code checks the model | The checks of `ground` decide what stays in the spec, so a wrong model answer does not reach the file | `src/spec/ground.py::ground_spec`, `src/spec/ground.py::check_spec`, `src/spec/prompt.py::PROMPT_VERSION` | [ADR 0002](adr/0002-ports-codes-and-config-at-the-boundary.md) | `src/spec/tests/test_prompt_pin.py::test_first_pass_prompt_hash_is_pinned` |

## Use and extend each pattern

### Composition root

- **Use:** `pipeline.service.run` joins the features for one Reel. Only `cli` calls it.
- **Extend:** add a step in `run`, with its port as an argument. Do not import `pipeline` from a feature.

### Ports and fakes

- **Use:** a feature asks for a narrow `Protocol`, not for an adapter. A test gives the fake.
- **Extend:**
  1. Add `<feature>/ports.py` with 2 methods or fewer.
  2. Add `<feature>/fakes.py` and one contract test that runs on the fake and on the real adapter.
  3. Give the real adapter in `pipeline` or in `cli`.

### One model door

- **Use:** each model call goes through `Provider`. Only `gateway` imports `httpx` and `ollama`.
- **Extend:** add a model in `reel2spec.toml`, not in code.

### Closed codes

- **Use:** code raises an error that maps to one member of `Code`. `EXIT_CODES` maps the code to an exit code.
- **Extend:**
  1. Add the member to `Code`.
  2. Add one row to `EXIT_CODES`.
  3. Add the Cause and the Fix lines in `cli`.

### Configuration at the boundary

- **Use:** `load_settings` reads `reel2spec.toml`, the environment and `.env` once. The rest of the code gets a `Settings` value.
- **Extend:** add the field to `Settings` and the value to `reel2spec.toml`. Never read `os.environ` in another feature.

### Code checks the model

- **Use:** the model writes a draft. `ground_spec` drops each item that the evidence does not support. Evidence text is untrusted.
- **Extend:** add a check to `ground.py`, with a test. A change of the prompt text changes its hash, so run the spec eval again and set `PROMPT_VERSION` anew.
