---
description: "instagram-reader."
tags: [docs, readme]
timestamp: 2026-12-21T00:00:00Z
---

# instagram-reader

`reel2spec <reel>` turns each Instagram Reel into a research spec: `specs/<id>.json` and `specs/<id>.md`. It also saves the proof as `specs/<id>.evidence.txt`: only the source lines that the spec cites.

## Setup

1. Install the packages: `uv sync`
2. Install `ffmpeg` (for example `brew install ffmpeg`).
3. Install Ollama and pull the local model: `ollama pull gemma4:26b`
4. For OpenRouter only: copy `.env.example` to `.env` and put the key after `OPENROUTER_API_KEY=`. The local model needs no key.
5. Check the setup: `make doctor`

## Run it

```text
make spec REEL=<id>
make spec REEL="<id> <id> <url>"
make spec REEL="https://www.instagram.com/reel/<id>/?igsh=<code>"
make spec-openrouter REEL=<id>
make help
```

- A Reel is an ID or a link. The tool drops the part of a link after `?`.
- Put a link in quotes. Without quotes, `zsh` reads the `?` as a file pattern and stops with `no matches found`.
- `REEL` takes one Reel or a list. The tool runs the Reels one after the other.
- The local model is the default. `make spec-openrouter` asks OpenRouter first.
- `ARGS` passes flags, for example `ARGS="--no-comments --keep-media"`.

The same without `make`:

```text
uv run reel2spec "<reel>" ["<reel>" ...] [--openrouter] [--cookies PATH] [--no-comments] [--keep-media] [--verbose]
```

The command prints one line for each step, with its result and its time:

```text
[1/7] Fetch the Reel ... <id>, 14 s of video (6.4 s)
[2/7] Extract the audio and the frames ... 15 frames (0.6 s)
[3/7] Transcribe the speech ... 3 segments, language en (6.2 s)
[4/7] Read the on-screen text ... 37 lines, 4 subtitle lines dropped (2.7 s)
[5/7] Describe the frames ... 8 notes (5.7 s)
[6/7] Redraw the infographics ... 2 infographics (9.3 s)
[7/7] Write the spec ... 8 insights, 0 flow stages, 2 facts, 17 entities, 1 claims, 0 findings (18.1 s)
Done in 49 s. Spec: specs/<id>.md
```

For a list, each line starts with the Reel, for example `[2/3 <id>]`. A failure does not stop the list. The run ends with a summary:

```text
Summary: 2 of 3 Reels done.
ok      <id>  specs/<id>.md
failed  <id>  Instagram does not give this Reel. Log: out/logs/<time>-<id>.log
ok      <id>  specs/<id>.md
```

## When a run fails

The last lines name the step, the cause, the fix and the log file:

```text
[5/7] Describe the frames ... failed
reel2spec: the step 'Describe the frames' failed.
  Cause: Ollama does not answer
  Fix:   Start it with `ollama serve`, then run again
  Log:   out/logs/<time>-<id>.log
```

- Exit code 0 is success.
- Exit code 1 means that a step failed, or that a Reel of a list failed.
- Exit code 2 means that Instagram asks for a login: pass `--cookies PATH`. When you gave a cookies file, export a new one.
- Exit code 3 means bad input or bad setup. No Reel is downloaded. The causes are:
  - a value that is no Reel
  - no key for `--openrouter`
  - no file at the cookies path, or a file that is not in the Netscape format
  - a bad `reel2spec.toml`, or a settings file that cannot be read
  - a folder that cannot be written
- `make` shows a code as `Error <n>`.
- Each run writes a log to the folder `log_dir`, `logs` in `out/` by default. The log holds each step, each model call and the full error. It never holds a key, a cookie value, a prompt or evidence text.
- Add `--verbose` to print the full error on the screen too.
- When OpenRouter fails, the local model answers. The run prints a warning with the reason, and the section Checks of the spec holds the same note.
- `make doctor` checks `ffmpeg`, Ollama, the local model, the folders, the key and the cookies file. It makes no call to Instagram or OpenRouter.

The spec has 18 sections. The first ones are Summary, Infographics, Insights, Steps, Flow, Examples, Facts, Terms, Entities, Claims and Comments. The last ones are Research questions, Data to collect, Next actions, Testable now, Ambiguities, Source and Checks.

- The Summary holds one sentence. It gives the central idea, the caveat of the author, the problem, the solution, the type and the proof that the author shows.
- The Infographics section shows a screenshot of each infographic. Below it stands the same content as a Mermaid diagram or as a table. A tier list is a table with the tier, the item and the reason from the speech.
- The screenshots stay in `specs/<id>/`. A screenshot can show the face of a person, and `specs/` is git-ignored.
- The Source section counts the unique on-screen lines, and the on-screen frames and comments that the spec cites.
- A term is marked "defined in source" or "not defined in source".
- An insight has a kind: mapping, steps, comparison, recommendation, warning, definition, analogy or other.
- The Steps section holds the prerequisites, the steps and the expected result. It says "not stated in source" where the Reel is silent.
- The Flow section is for a Reel that explains a process or a diagram. It gives each stage in order with its role. It gives each link between two stages, with each loop. It adds a Mermaid diagram of them when no infographic shows it.
- An example is one whole case of the Reel: the input, the decision and the result.
- A claim is one statement that a test can prove false, with its metric, its baseline and its pass threshold.
- The Comments section holds each correction, confirmation, question and link from the comments.
- The next actions are in the order of the work: feasibility check, build, measure, research.
- The section Testable now says if a test is possible now, and names the one blocker.
- Code, not the model, sets these parts. They are the type `tutorial` only with steps and the order of the next actions. They are also an ambiguity for each open point, and the spelling of a name that the speech and the screen write in two ways. The last part is the answer to "testable now". `docs/spec.md` lists each rule.
- A fact is one technical detail: a number, a version, a command, a setting, a price, a link or a line of code.
- Code checks each fact against the evidence. It drops a value that the evidence does not hold, and it flags a value that only a frame note holds. The section Checks lists each one.
- The tool leaves the author's self-promotion out of the spec: a request to comment or follow, a link in bio, an offer of a guide. The line `promotion_lines_dropped` in the Source section counts the evidence lines that it removed.

`specs/<id>.json` holds `schema_version`, `meta` (the source, the models and the counts), `spec`, `visuals` and `findings`. `specs/schema.json` is the JSON Schema of that file.

## Owner actions

- Set the key `OPENROUTER_API_KEY` for OpenRouter. The tool reads it from the shell first, then from the file `.env`. The file `.env` is git-ignored.
- You can also give the key as a parameter: `make spec-openrouter REEL=<id> OPENROUTER_API_KEY=<key>`. Prefer `.env`, because a parameter stays in the shell history.
- Export a cookies file from a browser that is logged in to a throwaway Instagram account. Never use your main account: automated access breaks the Instagram terms, and the account can be restricted. Pass it with `--cookies`, or set `REEL2SPEC_COOKIES` in the shell or in `.env`. The `*cookies*.txt` files are git-ignored.
- Freeze the test split one time before the first spec eval: `PYTHONPATH=$HOME/.claude/plugins/cache/agentic-dev-kit/eval-kit/0.4.0/src uv run python -m devkit_evals.labels freeze --root evals --app reel2spec`
- Run the ingest eval: `make eval-ingest`. It needs an English, a Swedish and a Ukrainian voice of macOS. `Error 3` means that a voice is missing, and the last line says where to install it.
- Run the infographic eval: `make eval-visual`
- List the frames to check by eye after a run: `make audit`
- Run the spec eval: `make eval-spec CHAIN=1` (or `make eval-spec MODEL=<ref>`)
- Set the bars: only the owner edits the `thresholds.yaml` files in `evals/ingest/` and `evals/reel2spec/eval/`.

## Data that leaves the machine

- Instagram requests: the fetch of the Reel, its caption and its comments.
- Hugging Face requests: the speech step asks `huggingface.co` for the revision of the speech model in each run. The first run downloads the model. The request names the model and holds no text, sound or frame of the Reel.
- The local model is the default. Then a run makes only the requests to Instagram and Hugging Face. The evidence stays on the machine, unless `OLLAMA_HOST` names another machine. `make doctor` shows such a host. The flag `--local` says the same and changes nothing.
- With `--openrouter`, the evidence text plus up to 16 frames go to OpenRouter: 8 for the frame notes and 8 for the infographics. Each request asks for a provider that keeps no data. With no such provider, the local model answers.
- The tool never prints or stores a key or a cookie value. It replaces the key with `[hidden]` in each error text and in the log.

## Live checklist

Run the command on 3 to 5 real Reels. For each Reel, check that:

- `specs/<id>.json` and `specs/<id>.md` both exist.
- Each claim has a source tag that is in the evidence.
- The entities are real.
- The language is right.
- `work/` is empty after the run.
