---
description: "The model gateway: the providers, the fallback chain and the run log."
tags: [agents, gateway]
timestamp: 2026-12-21T00:00:00Z
---

# gateway

**Bottom line:** `gateway` is the one door to a model. It runs OpenRouter and Ollama with a fallback and writes a run log without keys.

## Why

Each model call must go through one place. That place hides keys, records the run and picks the fallback.

## How

| File | What it holds |
|---|---|
| `llm.py` | `OllamaProvider`, `FallbackProvider`, `Recorded`, `build_provider`, `pulled_models`, `model_context` and `MissingKey`. The only file that imports `ollama` |
| `runlog.py` | `run_log`, `Redacting` and `safe_trace`: the run log with redaction |
| `shape.py` | `fits`: the check of an answer against its JSON schema. `CutAnswer` and `FullContext`: the errors of an answer that is not whole |
| `ports.py` | `Provider`: the port of one model call, and `LlmResult` |
| `fakes.py` | `FakeProvider`: the fake of `Provider` |
| `transport.py` | The error classes of `httpx`, for `cli` |
| `__init__.py` | The package marker |
| `openrouter.py` | `OpenRouterProvider`, `ProviderError` and the check that an answer is whole |
| `tests/` | The tests of this feature, listed under "Tests" |

- **Bad answers:** `FallbackProvider` asks the local model when an OpenRouter answer is cut, empty, stopped by an error or outside the schema.
- **Schema check:** `fits` refuses only what Pydantic also refuses. It accepts a number or a boolean as text, because Pydantic does.
- **Reasons:** `Recorded` starts a new list of reasons for each Reel. A lasting failure, such as status 401, is also the reason of each later Reel that needs a model.
- **Cut answer:** `OllamaProvider` raises `CutAnswer` when the local model stops at `MAX_OUTPUT_TOKENS`. A new prompt can help, so a caller can try again.
- **Full context:** `OllamaProvider` raises `FullContext` when Ollama refuses the prompt as too long, or when the token counts reach `ollama_num_ctx`. An answer that stops before the output limit also counts. A new try does not help. Only a larger value does.
- **Limit of the check:** The check needs the count of the full prompt. The MLX engine counts it also when a part comes from its cache. An answer that `is_runaway` stops has no counts.
- **Rules:** A test never calls a model API. Never log a key. A model ID comes from the settings.
- **Run:** `uv run pytest src/gateway -q`: runs the tests of this feature.
- **Map:** [src/AGENTS.md](../AGENTS.md) holds the feature map and the imports.

### The context size of the local model

`ollama_num_ctx` is 32768 tokens. These facts of 2026-12-23 give the reason:

| Fact | Value | Source |
|---|---|---|
| The largest context of `gemma4:26b` | 262144 tokens | `ollama show gemma4:26b` |
| The default of Ollama on the Mac of the owner, with 48 GB | 32768 tokens | The server log: `default_num_ctx`. `ollama show` names no `num_ctx` |
| The output limit | 4096 tokens | `MAX_OUTPUT_TOKENS` |
| The largest prompt of the last spec eval | 2658 tokens | `evals/reel2spec/eval/calls.jsonl` |
| One image | 280 tokens | `vision_soft_tokens_per_image` in the model config |

- **Room:** The value leaves 28672 tokens for the prompt and its image. That is 10 times the largest prompt of the eval.
- **Same value as before:** Ollama gave this Mac 32768 tokens with no setting. Ollama takes its default from the video memory, so another Mac can get a smaller context. The setting makes the runs equal.
- **Memory cost:** An estimate from the model config gives 0.8 GiB for a full context. The 5 full layers need 20 KiB for each token. The 25 sliding layers need 0.2 GiB and stop at 1024 tokens.
- **A larger value:** 65536 tokens need 1.5 GiB, and 262144 tokens need 5.2 GiB.

### Tests

| File | What it proves |
|---|---|
| `test_provider_contract.py` | One contract test that runs on the fake and the real providers |
| `test_one_door.py` | Tests that the door is the only way to a model |
| `test_llm.py` | Tests of the providers with a fake client |
| `test_answers.py` | Tests of cut, failed and misshaped answers of OpenRouter and of the time limit |
| `test_context.py` | Tests of the context size and of a cut answer of the local model |
| `test_reasons.py` | Tests of the fallback reasons of each Reel |
| `test_shape.py` | Tests of the schema check |
| `test_runlog.py` | Tests of the run log and the redaction |
| `test_fallback.py` | Tests of the fallback, its reasons and the failures that cannot heal |
| `test_whole_answers.py` | Tests that a cut or failed answer never counts as whole |
