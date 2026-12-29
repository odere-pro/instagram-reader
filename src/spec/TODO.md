---
description: "Open items of spec."
tags: [todo, spec]
timestamp: 2026-12-21T00:00:00Z
---

# TODO: spec

**Bottom line:** 3 open items. Remove an item when it is done.

| Item | Why it is open | Who decides |
|---|---|---|
| Stop a runaway answer that the guard does not know | Some runaway answers of the local model ran to the limit of 4096 tokens, 70 s for each try. The guard knows blank lines and a repeat of 40 characters or less. No sample of the other form exists | The owner, when a run shows it again |
| An order on screen with no word for a model | In a how-to Reel, a screen line such as `Add X to the products` reads like a step of the Reel. In a trial of 2026-12-23, `gemma4:26b` wrote 2 of 20 on-screen orders into the spec, both of this kind. Code cannot tell this line from a step | Project owner |
| A full context in a later call shows only in the log | `later_answer` keeps the spec so far on each error, so `FullContext` in the gap call, the name call or the comment call gives no finding | The owner |
