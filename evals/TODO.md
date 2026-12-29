---
description: "Open items of the evals folder."
tags: [todo, evals]
timestamp: 2026-12-21T00:00:00Z
---

# TODO: evals

**Bottom line:** 4 open items. Remove an item when it is done.

| Item | Why it is open | Who decides |
|---|---|---|
| No bar for 5 counted scores | The scorer counts `term_recall`, `variants_merged`, `comment_note_given`, `caveat_given` and `proof_kind`. Each has 4 cases, so 12 trials in a run of 3. The run of 2026-12-22 on `gemma4:26b` gives 12 of 12 for each one. Set each bar | Project owner |
| 2 held-out cases miss with `spec-v22` | The run of 2026-12-24 on `gemma4:26b` with `spec-v22` passes each bar: 129 of 131 cases, and 99 of 99 dev cases. `h29` misses its term in 6 of 6 runs of `spec-v22`. `h24` names the offer in 3 of 6. Both passed 3 of 3 with `spec-v21`. The first prompt and the term code are equal in both versions, and the offer finder gives the same result for both cases. The 3 new dev term cases, 97 to 99, pass in each run. Decide: the label of `h29`, and if `h24` needs a dev case in Ukrainian | Project owner |
| No bar for the infographic eval | `make eval-visual` prints the counts of the kinds, the names, the arrows and the tiers. Set each bar | Project owner |
| An unwanted drawing shows no invented name | When a case wants no drawing, `visual_eval.py` counts the miss `kind` only. `invented_names` and `invented_arrows` stay 0, and nobody checks the canary there. Decide if they must count | Project owner |
