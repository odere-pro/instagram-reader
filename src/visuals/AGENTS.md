---
description: "The infographic step: one frame of the Reel to a drawing that code checks."
tags: [agents, visuals]
timestamp: 2026-12-22T00:00:00Z
---

# visuals

**Bottom line:** `visuals` asks the vision model to redraw each infographic frame as data, and code checks the answer. It serves RS-36.

## Why

A reader checks a spec by eye. A diagram or a tier list in one line of text is not readable, and code cannot read the arrows of a picture.

## How

| File | What it holds |
|---|---|
| `prompt.py` | `VISUAL_PROMPT_VERSION`, `build_prompt` and `frame_pack`: the speech, the labels and the note of that frame |
| `draw.py` | `draw_visuals`: one model call for each frame, at most `ATTEMPTS` tries |
| `chain.py` | `seen_arrows`: a yes or no question for each arrow of a plain chain, because the model joins the names of a list |
| `check.py` | `checked`: the rules for each kind. `without_rankings`: the tier table replaces the ranking insights |
| `groups.py` | `aligned`: the rows of a chart with groups, each value in one column. `series`: the values of each group. `short_names`: the first word of a group when no other group has it |
| `gains.py` | `explained_gains`: the two rows of a chart that give the gain of a claim |
| `ranks.py` | `rank_findings`: a check for a text that names a winner with the lower values of a chart. `says_winner`: if a text says that one group beats another one |
| `marks.py` | `settled_marks`: a comparison of two groups for a claim whose pass mark is a gain of one group |
| `repeat.py` | `tells`, `repeats`, `better` and `same_page`: the rules for a drawing or a screen that another one repeats. `part_of`: a ranking behind a card. `continues` and `joined`: a table that scrolls. `replaces`: a later version of a table. `with_lost_texts`: the reason, label or detail that only the dropped drawing holds |
| `fakes.py` | The evidence, the drawings and the provider for the tests |
| `__init__.py` | The package marker |
| `tests/` | The tests of this feature, listed under "Tests" |

- **Rules:** The frame and the evidence are untrusted. Change `VISUAL_PROMPT_VERSION` with each change of the prompt, and run `make eval-visual`.
- **Labels of one frame:** With the labels of each frame in the prompt, the local model drew the diagram of one frame under another one.
- **Last try:** With the speech in the prompt, the local model gave 3 bad answers for one dense diagram. With the labels of the frame only, it drew the diagram at once. Thus the last try holds no speech.
- **One row:** The local model wrote a headline, a meme or one fact as a table with one row. Such a table tells less than its screenshot.
- **Optional fields:** The lists of `Drawing` have defaults. With each list required, the local model wrote endless spaces after the rows and broke the JSON.
- **Empty cells:** A cell of an earlier table can be empty in `repeats`. An empty cell of the later table never equals a text. Two names with different numbers are never the same.
- **Check marks:** `plain` and `key` read a cell with `✓` as `yes` and a cell with `✗` as `no`. The drawing keeps the mark.
- **Copy of a ranking:** `without_rankings` compares whole items, because two rankings of models share words such as `Flash`. A misheard name is still the same item.
- **Run:** `uv run pytest src/visuals -q`: runs the tests of this feature.
- **Map:** [src/AGENTS.md](../AGENTS.md) holds the feature map and the imports.

### Tests

| File | What it proves |
|---|---|
| `test_prompt.py` | The prompt hash pinned to its version |
| `test_draw.py` | Tests of the calls, the retry and the repeated frames |
| `test_check.py` | Tests of each rule |
| `test_kept_content.py` | Tests that a kept drawing or table loses no reason, label, detail or row |
| `test_repeat.py` | Tests of the repeats: hidden letters, a new column, other numbers |
| `test_cut_drawings.py` | Tests of a cut drawing answer |
| `test_groups.py` | Tests of the chart with groups and of the gain of a claim |
| `test_marks.py` | Tests of the pass mark of a claim that names a winner |
| `test_ranks.py` | Tests of the check for a winner with the lower values |
| `test_final_version.py` | Tests of the last version of a table, the options and the check marks |
| `test_second_look.py` | Tests of the chain question, the covered ranking and the last try |
