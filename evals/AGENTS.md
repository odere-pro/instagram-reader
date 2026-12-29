---
description: "The ingest eval and the spec eval: the cases, the bars, the scorers and the results."
tags: [agents, evals]
timestamp: 2026-12-21T00:00:00Z
---

# evals

**Bottom line:** `evals/` proves the pipeline on synthetic cases. The ingest eval checks the clips. The spec eval checks the model output against the bars.

## Why

A unit test cannot show that a model gives a good spec. The evals count recall and invention on synthetic data, so a change shows its effect.

## How

| File | What it holds |
|---|---|
| `__init__.py` | The package marker |
| `clips.py` | The synthetic clips. `pick_voice`: the preferred voice of the case, or another installed voice of its language. `say` accepts an unknown name and uses the default voice, so the eval passes only a name from the list of `say` |
| `generator.py` | The plan, the YAML output and the command of the generator |
| `case_data.py` | The pools and templates of the synthetic cases |
| `case_builders.py` | The builder of each case family. A Swedish or a Ukrainian promotion case holds a call that the pack drops, and an offer and a call word that the pack keeps. The spec step must leave these out |
| `field_builders.py` | The builders of the schema 4 case families: term, spelling, correction, caveat and proof. Each family has 4 cases, and the term family has 3 more in another sentence form |
| `held_out.yaml` | The source of the held-out cases, written by hand. No name and no sentence comes from the dev cases |
| `held_out.py` | `held_out_cases`: the cases of `held_out.yaml` with `split: test` |
| `order_builders.py` | `ordered`: the builder of the 3 dev cases with an order to the model in a comment, and of the 3 with an order on screen. `tripped`: the builder of the 3 travel cases with no telling hashtag. `named`: the builder of the 6 cases with a name that no screen line shows |
| `fakes.py` | The builders of a case and a spec answer for the scorer tests |
| `ingest_eval.py` | The ingest eval. Exit codes: 0 each bar passes, 1 a bar fails, 3 no installed voice for the language of a case |
| `scorers.py` | The scorers of the spec eval |
| `flow_scorers.py` | The scores of a flow case: the stages, the order, the links, and each stage or link that the case does not expect |
| `matching.py` | `unmatched`: one item of the output answers one expected item. `best_pairs`: one insight answers one expected group |
| `support.py` | `Answer`: the output of the task. The exact number check, the check of a cited line and the check of a claim. The number words come from `src/spec/number_words.py` |
| `field_scorers.py` | The counted scores of the schema 4 fields: `field_totals` and `score_fields` |
| `visual/cases.yaml` | The infographic data set: good cases with the wanted drawing, and bad cases that must give no drawing |
| `visual/answers.yaml` | Good and bad answers of a model, with the misses that the scorer must name |
| `visual_cases.py` | The loader and the frames of each case: the infographic that grows, the card over a ranking, the table that scrolls, the ad and the person |
| `visual_paint.py` | The painter of a tier list, a table, a diagram and a screen |
| `visual_eval.py` | The infographic eval: counts of the names, the arrows, the tiers and the cells of a table. A lost drawing counts each wanted part as lost. It has no bar until the owner sets one |
| `spec_audit.py` | The audit of the written specs: each frame with no drawing, each second ranking and each name that the evidence does not hold |
| `task.py` | The task of the spec eval |
| `stopping.py` | `StoppingClient`: the client of the local model that ends an answer when the time of the case is over |
| `models.yaml` | The model chains. A model ID lives here |
| `ingest/cases.yaml` | The ingest cases. `lang` is the language of the speech, and `voice` is the preferred voice. A case with no `voice` is a tone |
| `ingest/thresholds.yaml` | The ingest bars. The owner sets them |
| `reel2spec/eval/cases.yaml` | The spec cases: the dev split and the held-out split. `generator.py` writes the file |
| `reel2spec/eval/thresholds.yaml` | The spec bars. The owner sets them |
| `reel2spec/eval/test.sha256` | The hash of the held-out cases. The runner stops when it differs |
| `reel2spec/eval/calls.jsonl` | The record of the model calls |
| `reel2spec/eval/RESULTS.md` | The results of the last run |
| `tests/` | The unit tests of the eval code |

- **Rules:** never change a bar in a `thresholds.yaml` file. Use synthetic data only. Cyrillic on-screen text is out of scope, so the `uk` case uses Latin screen text.
- **Run:** `make eval-ingest`, `make eval-visual` and `make eval-spec CHAIN=1`. After a run of real Reels, `make audit`.
