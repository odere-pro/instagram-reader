---
description: "The decision to reach each outside call through a narrow port, to close the error codes and to read the configuration only at the boundary."
tags: [adr, docs]
timestamp: 2026-12-21T00:00:00Z
---

# ADR 0002: ports, closed codes and configuration at the boundary

**Bottom line:** each outside call goes through a narrow port with a fake. Each error has one closed code. Only `config` and `cli` read the environment. Model IDs live in `reel2spec.toml`. A gate checks each rule.

| Field | Value |
|---|---|
| Status | Accepted |
| Date | 2026-12-21 |
| Requirement | RS-24, RS-25, RS-26 |
| Source | `src/kernel/ports.py`, `src/kernel/codes.py`, `src/cli/exits.py`, `src/config/settings.py`, `reel2spec.toml` |

## Context

Before the change, a test reached outside calls by patching. The error classes had no closed list, so an exit code could drift. The environment was read in more than one place. Model IDs were in code, and the docs said they were in a file.

## Options

1. **Keep patching in tests.** No code change, but each test knows the inside of the code.
2. **Narrow ports with fakes and contract tests.** A test gives a fake. A contract test runs the same checks on the fake and on the real adapter.

## Decision

Option 2, with these rules.

- A port is a `Protocol` with 2 methods or fewer, in `<feature>/ports.py`. Its fake is in `<feature>/fakes.py`. The ports are `Clock`, `Provider`, `Downloader` and `Runner`.
- Only `gateway` imports a model client (`httpx`, `ollama`). All model calls go through `Provider`.
- `kernel.codes.Code` is the closed list of error codes. `cli.exits.EXIT_CODES` maps each code once to an exit code. The exit codes 0, 1, 2 and 3 stay.
- Only `config` and `cli` read `os.environ`. A missing key stops the run with a setup error. No default key exists.
- Model IDs are in `reel2spec.toml`, not in code.
- Code checks the answer of the model. `spec.ground` stays the gate on each answer. `src/spec/tests/test_prompt_pin.py` pins the hash of the prompt text and the label `PROMPT_VERSION`.

## Consequences

- A new outside call needs a port, a fake and a contract test.
- A new error needs a member of `Code` and a row of `EXIT_CODES`.
- A change of the prompt text changes the hash and needs a new `PROMPT_VERSION`. The owner must then run the spec eval again.

## Enforcement

| Rule | Gate | Fails when |
|---|---|---|
| A port has 2 methods or fewer and a fake that fits it | `tests/test_boundaries.py` in `make test` | A port has more than 2 methods, or a fake does not satisfy its port |
| A contract test runs on the fake and on the real adapter | `src/<feature>/tests/test_*_contract.py` in `make test` | The fake and the adapter give different results |
| Only `gateway` imports a model client | `tests/test_boundaries.py` in `make test` | Another feature imports `httpx` or `ollama` |
| Each code maps once to one exit code | `src/cli/tests/test_exits.py` in `make test` | A code has no row or two rows |
| Only `config` and `cli` read the environment | `tests/test_boundaries.py` in `make test` | Another feature reads `os.environ` |
| Model IDs are in `reel2spec.toml` | `tests/test_boundaries.py` in `make test` | A model ID is in `src/` |
| The prompt text stays the same | `src/spec/tests/test_prompt_pin.py` in `make test` | The hash of the prompt changes |
| Each pattern has a code ref that resolves | `tests/test_patterns_doc.py` in `make test` | A ref in `docs/patterns.md` names a missing file or name |
