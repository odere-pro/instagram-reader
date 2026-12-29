---
description: "Good and bad examples of the output of reel2spec: tier lists, diagrams, reasons, ads and tables."
tags: [docs]
timestamp: 2026-12-22T16:05:55Z
---

# Examples: good and bad specs

**Bottom line:** a correct spec shows the content of the Reel in the form that the content has. A ranking is a table, a diagram is a diagram, and a missing fact stays empty.

- The renderer of `reel2spec` printed each **Good** block. No **Bad** block is output of the tool.
- All names and numbers are synthetic.
- A source tag names the origin of a row: automatic speech recognition (ASR) or optical character recognition (OCR).
- In a real spec, a screenshot stands above each redrawn infographic. Section 2 shows those lines, and the other sections show only the redrawn part.
- The rules are in [spec.md](spec.md), in the sections "RS-11 form of each part" and "RS-36 infographic rules".

## 1. A tier list is a table

**Bad**

- **Ranking** (comparison): D tier: Dogwood 9B, S tier: Alder 5 Pro, B tier: Cedar 27B, A tier: Birch 2 Mini [ASR 00:00]

**Good**

| Tier | Item | Reason |
|---|---|---|
| **S** | Alder 5 Pro | biggest brain of the group |
| **A** | Birch 2 Mini | double the speed |
| **B** | Cedar 27B | still refuses some requests |
| **D** | Dogwood 9B | only runs on a laptop |

**Why:** the table gives each item its own row, its tier and its reason, in the order S to D.

## 2. A diagram keeps its frame, its inner items and its loop

**Bad**

```mermaid
flowchart TD
    n1["Request"]
    n2["Planner"]
    n3["Rule Check"]
    n4["Worker"]
    n5["Answer"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```

**Good**

The spec first prints the title, the screenshot and the frame number:

```markdown
### Safe agent

<img src="tree_talk/frame_012.jpg" alt="Safe agent" width="360">

*Frame 12 of the Reel*
```

The spec then prints the diagram:

```mermaid
flowchart TD
    n1["Request"]
    subgraph g1["GUARD RAIL"]
        n2["Planner<br/>goal · limits"]
        n3["Rule Check<br/>cost · access"]
        n4["Worker"]
    end
    n5["Answer"]
    n1 -->|"goal"| n2
    n2 -->|"plan"| n3
    n3 -->|"rejected"| n2
    n3 -->|"approved"| n4
    n4 -->|"done"| n5
```

**Why:** the good diagram keeps the frame `GUARD RAIL`, the items in the boxes and the arrow `rejected` that goes back to the planner.

## 3. Two close names are two rows

**Bad**

| Tier | Item | Reason |
|---|---|---|
| **S** | Elm 4 | the workhorse |
| **A** | Elm 4 Flash | same weights and double the speed |

**Good**

| Tier | Item | Reason |
|---|---|---|
| **S** | Elm 4 | the workhorse |
| **A** | Elm 4 Flash Fast | same weights and double the speed |
| **B** | Elm 4 Flash | good but slow |

**Why:** Elm 4 Flash and Elm 4 Flash Fast are two models, and the bad table gives one model the tier of the other.

## 4. An arrow ends at a real box

**Bad**

```mermaid
flowchart TD
    n1["Service"]
    n2["Database"]
    n3["Cache"]
    n4["Queue"]
    n1 --> n5["three places"]
```

**Good**

```mermaid
flowchart TD
    n1["Service"]
    n2["Database"]
    n3["Cache"]
    n4["Queue"]
    n1 --> n2
    n1 --> n3
    n1 --> n4
```

**Why:** the infographic has no box with the name "three places", so each real box gets its own arrow.

## 5. A reason comes from the evidence

The speech says only that Birch 2 Mini "has double the speed". It gives no price.

**Bad**

| Tier | Item | Reason |
|---|---|---|
| **S** | Alder 5 Pro | biggest brain of the group |
| **A** | Birch 2 Mini | costs 40% less than Cedar 27B |

**Good**

| Tier | Item | Reason |
|---|---|---|
| **S** | Alder 5 Pro | biggest brain of the group |
| **A** | Birch 2 Mini | not stated in source |

The last section of the same spec names the removal:

```markdown
## 18. Checks

- Removed the reason of 'Birch 2 Mini': the evidence does not hold it
```

**Why:** the evidence does not hold the price or the number 40, so code removes the reason and the table prints "not stated in source".

## 6. An ad or an empty card is no infographic

**Bad**

| Part | Count |
|---|---|
| answer cards | 120 |
| debug labs | 10 |

| Map 1 | Map 2 | Map 3 | Map 4 | Map 5 |
|---|---|---|---|---|
| ? | ? | ? | ? | ? |

**Good**

```markdown
## 2. Infographics

- none
```

**Why:** the first table sells the kit of the author, and the second table holds no content.

## 7. Facts, entities and claims are tables

**Bad**

- Build time: 1 min (number) [ASR 00:01]
- Deploy time: 10 min (number) [ASR 00:02]
- Alder 5 Pro (product), high [OCR frame 12]
- Birch 2 Mini (product), also written Birch two Mini, high [OCR frame 12]
- Birch 2 Mini has double the speed. Metric: speed. Verify: run one prompt set on each model and compare the times. [ASR 00:04]

**Good**

The section Facts:

| Fact | Value | Kind | Source |
|---|---|---|---|
| Build time | 1 min | number | [ASR 00:01] |
| Deploy time | 10 min | number | [ASR 00:02] |

The section Entities:

| Name | Type | Also written | Confidence | Source |
|---|---|---|---|---|
| **Alder 5 Pro** | product |  | high | [OCR frame 12] |
| **Birch 2 Mini** | product | Birch two Mini | high | [OCR frame 12] |

The section Claims:

| Claim | Metric | Baseline | Pass threshold | How to verify | Source |
|---|---|---|---|---|---|
| Birch 2 Mini has double the speed. | speed | not stated in source | not stated in source | Run one prompt set on each model and compare the times. | [ASR 00:04] |

**Why:** a table puts each field in its own column, so the reader can compare the rows and see what the source does not state.

## 8. A list with short arrows is a table

The whiteboard shows four skills. A short arrow stands before and after each word.

**Bad**

```mermaid
flowchart TD
    n1["Pruning"]
    n2["Grafting"]
    n3["Watering"]
    n4["Harvest"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```

**Good**

|  |
|---|
| Pruning |
| Grafting |
| Watering |
| Harvest |

**Why:** no line of the whiteboard joins two skills, so the bad diagram tells an order that the Reel does not show.

## 9. A drawing comes from its own frame

The frame shows a terminal with the result of `make test`. The speech tells how a planner, a builder and a reviewer work together.

**Bad**

```mermaid
flowchart TD
    n1["planner"]
    n2["builder"]
    n3["reviewer"]
    n1 --> n2
    n2 --> n3
```

**Good**

The title and the screenshot of the terminal, with no drawing. The section Flow of the spec holds the steps of the speech.

**Why:** a reader compares the drawing with the screenshot above it, and the two must show the same content.

## 10. A ranking behind a card is shown one time

The Reel builds a ranking item by item. In an early frame, a large card of the new item covers 2 tiers.

**Bad**

Two tables. The first one comes from the covered frame.

| Tier | Item |
|---|---|
| S | Alder 5 Pro |
| A | Birch |
| A | 7 |

**Good**

One table, from the frame that shows the whole ranking.

| Tier | Item |
|---|---|
| S | Alder 5 Pro |
| A | Birch 2 Mini |
| A | Hazel 3 Flash |
| B | Cedar 27B |

**Why:** the covered frame holds cut names and a wrong tier. The reader cannot tell which of two rankings is right.

## 11. A card is one row for each label, and one fact is a picture

The first frame shows a card: NAME Alder Grove, ROLE Gardener, COMPANY Tree Works. The second frame shows one large number with one line of text.

**Bad**

| | | | | | |
|---|---|---|---|---|---|
| NAME | Alder Grove | ROLE | Gardener | COMPANY | Tree Works |

| Model | Time |
|---|---|
| Elm 7B | 2.5 h |

**Good**

| | |
|---|---|
| NAME | Alder Grove |
| ROLE | Gardener |
| COMPANY | Tree Works |

The second frame is a picture: its title and its screenshot, with no table.

**Why:** a table with one row hides the pairs of a card, and it tells less than the screenshot of one fact.

## 12. A table that scrolls is one table

Two frames show the same table. The first frame shows the rows Soil to Roots. The second frame shows the rows Light to Fruit.

**Bad**

Two tables with the same title. The rows Light and Roots are in both.

**Good**

| area | finds |
|---|---|
| Soil | acid level |
| Water | flow per day |
| Light | hours of sun |
| Roots | depth in cm |
| Leaves | spots and holes |
| Fruit | count per tree |

**Why:** the reader gets each row one time and does not compare two tables row by row.
