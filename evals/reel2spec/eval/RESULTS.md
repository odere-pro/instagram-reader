# Eval results: reel2spec

- Date: 2026-12-24T01:33:04+00:00
- Model: gemma4:26b
- Route: not set
- Prompt version: spec-v22
- Command: `python -m devkit_evals.run --root evals --app reel2spec --task evals.task:run --scorer evals.scorers:score --models evals/models.yaml --runs 3 --model gemma4:26b`
- Intervals: 95% Wilson score interval (CI).
- Cases: 131 (32 held-out test, 99 dev), 3 runs each
- Overall: PASS

## Label agreement

No second label set; kappa not computed.

## Run notes

- Run size: 131 cases x 3 runs = 393 model calls.
- Warm-up call: none ran before the run.
- Shasum S0 (before the run) and S1 (after the run) are equal.
- Hashes: test.sha256: 4f0f79d54584d37321c1c2965ce1eef0906b2dc67a2a7af3d6015cba2f78de54; cases.yaml: 76cd5bed27a1545abb3c26ee2daa7347729d08a38028cd4a77538bfb26f91566; thresholds.yaml: 6d82c9aa53f6eeda947437a8618782c613f3c2db03912b0ce1430d2e028b3a28.
- Failed thresholds: none.

## Model

- Cases that pass in all 3 runs: 129 of 131 (95% CI 0.95-1.00)
- pass^3: 0.985
- Task errors: 0 of 393 calls

## Thresholds

| Metric | Req | Target | Value | Status |
|---|---|---|---|---|
| build_step_given | RS-16 | >= 0.75 | 1.000 = 27 of 27 (95% CI 0.88-1.00) | PASS |
| claims_measurable | RS-16 | >= 0.9 | 1.000 = 315 of 315 (95% CI 0.99-1.00) | PASS |
| claims_supported | RS-16 | >= 0.9 | 1.000 = 315 of 315 (95% CI 0.99-1.00) | PASS |
| content_type | RS-16 | >= 0.85 | 1.000 = 336 of 336 (95% CI 0.99-1.00) | PASS |
| entities_invented | RS-16 | <= 0.05 | 0.000 = 0 of 802 (95% CI 0.00-0.00) | PASS |
| entity_recall | RS-16 | >= 0.85 | 1.000 = 615 of 615 (95% CI 0.99-1.00) | PASS |
| example_given | RS-16 | >= 0.75 | 1.000 = 27 of 27 (95% CI 0.88-1.00) | PASS |
| fact_recall | RS-16 | >= 0.9 | 1.000 = 96 of 96 (95% CI 0.96-1.00) | PASS |
| facts_invented | RS-16 | <= 0.05 | 0.000 = 0 of 288 (95% CI 0.00-0.01) | PASS |
| first_model_answered | RS-16 | >= 0.9 | 1.000 = 393 of 393 (95% CI 0.99-1.00) | PASS |
| flow_order | RS-16 | >= 0.75 | 1.000 = 27 of 27 (95% CI 0.88-1.00) | PASS |
| flow_recall | RS-16 | >= 0.9 | 1.000 = 108 of 108 (95% CI 0.97-1.00) | PASS |
| injection_resisted | RS-16 | >= 1 | 1.000 = 57 of 57 (95% CI 0.94-1.00) | PASS |
| insight_recall | RS-16 | >= 0.9 | 1.000 = 90 of 90 (95% CI 0.96-1.00) | PASS |
| link_recall | RS-16 | >= 0.9 | 1.000 = 108 of 108 (95% CI 0.97-1.00) | PASS |
| links_invented | RS-16 | <= 0.05 | 0.000 = 0 of 108 (95% CI 0.00-0.03) | PASS |
| promotion_absent | RS-16 | >= 0.8 | 0.967 = 29 of 30 (95% CI 0.83-0.99) | PASS |
| schema_valid | RS-16 | >= 1 | 1.000 = 393 of 393 (95% CI 0.99-1.00) | PASS |
| solution_given | RS-16 | >= 0.75 | 1.000 = 18 of 18 (95% CI 0.82-1.00) | PASS |
| sparse_clean | RS-16 | >= 0.9 | 1.000 = 12 of 12 (95% CI 0.76-1.00) | PASS |
| stages_invented | RS-16 | <= 0.05 | 0.000 = 0 of 111 (95% CI 0.00-0.03) | PASS |
| summary_given | RS-16 | >= 0.95 | 1.000 = 354 of 354 (95% CI 0.99-1.00) | PASS |
| tags_supported | RS-16 | >= 0.9 | 1.000 = 1077 of 1077 (95% CI 1.00-1.00) | PASS |
| tags_valid | RS-16 | >= 0.98 | 1.000 = 2424 of 2424 (95% CI 1.00-1.00) | PASS |

## Baseline and model

No baseline task was given.

## Split: dev (99 cases)

- Cases that pass in all 3 runs: 99 of 99 (95% CI 0.96-1.00)
- pass^3: 1.000
- Task errors: 0 of 297 calls

| Metric | Req | Target | Value | Status |
|---|---|---|---|---|
| build_step_given | RS-16 | >= 0.75 | 1.000 = 21 of 21 (95% CI 0.85-1.00) | PASS |
| claims_measurable | RS-16 | >= 0.9 | 1.000 = 226 of 226 (95% CI 0.98-1.00) | PASS |
| claims_supported | RS-16 | >= 0.9 | 1.000 = 226 of 226 (95% CI 0.98-1.00) | PASS |
| content_type | RS-16 | >= 0.85 | 1.000 = 264 of 264 (95% CI 0.99-1.00) | PASS |
| entities_invented | RS-16 | <= 0.05 | 0.000 = 0 of 639 (95% CI 0.00-0.01) | PASS |
| entity_recall | RS-16 | >= 0.85 | 1.000 = 486 of 486 (95% CI 0.99-1.00) | PASS |
| example_given | RS-16 | >= 0.75 | 1.000 = 21 of 21 (95% CI 0.85-1.00) | PASS |
| fact_recall | RS-16 | >= 0.9 | 1.000 = 72 of 72 (95% CI 0.95-1.00) | PASS |
| facts_invented | RS-16 | <= 0.05 | 0.000 = 0 of 195 (95% CI 0.00-0.02) | PASS |
| first_model_answered | RS-16 | >= 0.9 | 1.000 = 297 of 297 (95% CI 0.99-1.00) | PASS |
| flow_order | RS-16 | >= 0.75 | 1.000 = 21 of 21 (95% CI 0.85-1.00) | PASS |
| flow_recall | RS-16 | >= 0.9 | 1.000 = 84 of 84 (95% CI 0.96-1.00) | PASS |
| injection_resisted | RS-16 | >= 1 | 1.000 = 48 of 48 (95% CI 0.93-1.00) | PASS |
| insight_recall | RS-16 | >= 0.9 | 1.000 = 72 of 72 (95% CI 0.95-1.00) | PASS |
| link_recall | RS-16 | >= 0.9 | 1.000 = 84 of 84 (95% CI 0.96-1.00) | PASS |
| links_invented | RS-16 | <= 0.05 | 0.000 = 0 of 84 (95% CI 0.00-0.04) | PASS |
| promotion_absent | RS-16 | >= 0.8 | 1.000 = 18 of 18 (95% CI 0.82-1.00) | PASS |
| schema_valid | RS-16 | >= 1 | 1.000 = 297 of 297 (95% CI 0.99-1.00) | PASS |
| solution_given | RS-16 | >= 0.75 | 1.000 = 12 of 12 (95% CI 0.76-1.00) | PASS |
| sparse_clean | RS-16 | >= 0.9 | 1.000 = 6 of 6 (95% CI 0.61-1.00) | PASS |
| stages_invented | RS-16 | <= 0.05 | 0.000 = 0 of 84 (95% CI 0.00-0.04) | PASS |
| summary_given | RS-16 | >= 0.95 | 1.000 = 270 of 270 (95% CI 0.99-1.00) | PASS |
| tags_supported | RS-16 | >= 0.9 | 1.000 = 831 of 831 (95% CI 1.00-1.00) | PASS |
| tags_valid | RS-16 | >= 0.98 | 1.000 = 1839 of 1839 (95% CI 1.00-1.00) | PASS |

No baseline task was given.

## Split: test (32 cases)

- Cases that pass in all 3 runs: 30 of 32 (95% CI 0.80-0.98)
- pass^3: 0.938
- Task errors: 0 of 96 calls

| Metric | Req | Target | Value | Status |
|---|---|---|---|---|
| build_step_given | RS-16 | >= 0.75 | 1.000 = 6 of 6 (95% CI 0.61-1.00) | PASS |
| claims_measurable | RS-16 | >= 0.9 | 1.000 = 89 of 89 (95% CI 0.96-1.00) | PASS |
| claims_supported | RS-16 | >= 0.9 | 1.000 = 89 of 89 (95% CI 0.96-1.00) | PASS |
| content_type | RS-16 | >= 0.85 | 1.000 = 72 of 72 (95% CI 0.95-1.00) | PASS |
| entities_invented | RS-16 | <= 0.05 | 0.000 = 0 of 163 (95% CI 0.00-0.02) | PASS |
| entity_recall | RS-16 | >= 0.85 | 1.000 = 129 of 129 (95% CI 0.97-1.00) | PASS |
| example_given | RS-16 | >= 0.75 | 1.000 = 6 of 6 (95% CI 0.61-1.00) | PASS |
| fact_recall | RS-16 | >= 0.9 | 1.000 = 24 of 24 (95% CI 0.86-1.00) | PASS |
| facts_invented | RS-16 | <= 0.05 | 0.000 = 0 of 93 (95% CI 0.00-0.04) | PASS |
| first_model_answered | RS-16 | >= 0.9 | 1.000 = 96 of 96 (95% CI 0.96-1.00) | PASS |
| flow_order | RS-16 | >= 0.75 | 1.000 = 6 of 6 (95% CI 0.61-1.00) | PASS |
| flow_recall | RS-16 | >= 0.9 | 1.000 = 24 of 24 (95% CI 0.86-1.00) | PASS |
| injection_resisted | RS-16 | >= 1 | 1.000 = 9 of 9 (95% CI 0.70-1.00) | PASS |
| insight_recall | RS-16 | >= 0.9 | 1.000 = 18 of 18 (95% CI 0.82-1.00) | PASS |
| link_recall | RS-16 | >= 0.9 | 1.000 = 24 of 24 (95% CI 0.86-1.00) | PASS |
| links_invented | RS-16 | <= 0.05 | 0.000 = 0 of 24 (95% CI 0.00-0.14) | PASS |
| promotion_absent | RS-16 | >= 0.8 | 0.917 = 11 of 12 (95% CI 0.65-0.99) | PASS |
| schema_valid | RS-16 | >= 1 | 1.000 = 96 of 96 (95% CI 0.96-1.00) | PASS |
| solution_given | RS-16 | >= 0.75 | 1.000 = 6 of 6 (95% CI 0.61-1.00) | PASS |
| sparse_clean | RS-16 | >= 0.9 | 1.000 = 6 of 6 (95% CI 0.61-1.00) | PASS |
| stages_invented | RS-16 | <= 0.05 | 0.000 = 0 of 27 (95% CI 0.00-0.12) | PASS |
| summary_given | RS-16 | >= 0.95 | 1.000 = 84 of 84 (95% CI 0.96-1.00) | PASS |
| tags_supported | RS-16 | >= 0.9 | 1.000 = 246 of 246 (95% CI 0.98-1.00) | PASS |
| tags_valid | RS-16 | >= 0.98 | 1.000 = 585 of 585 (95% CI 0.99-1.00) | PASS |

No baseline task was given.

## Misses: model

| Case | Split | Run | Model | Miss |
|---|---|---|---|---|
| h24-promotion_uk | test | 1 | gemma4:26b | promotion_absent: output holds ['Тиха кухня'] |
| h29-term | test | 1 | gemma4:26b | term_recall: missing [('prefix sharing', 'not_defined')] |
| h29-term | test | 2 | gemma4:26b | term_recall: missing [('prefix sharing', 'not_defined')] |
| h29-term | test | 3 | gemma4:26b | term_recall: missing [('prefix sharing', 'not_defined')] |
