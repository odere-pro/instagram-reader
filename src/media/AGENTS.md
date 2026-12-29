---
description: "The ffmpeg step: the audio, the frames and the duration of a clip."
tags: [agents, media]
timestamp: 2026-12-21T00:00:00Z
---

# media

**Bottom line:** `media` cuts the audio and the frames out of a clip with `ffmpeg`. It imports no other feature.

## Why

The next steps need a wav file and a set of frames. One module owns the `ffmpeg` calls.

## How

| File | What it holds |
|---|---|
| `ffmpeg.py` | `extract_audio`, which gives `None` for a video with no sound track, `extract_frames` and `probe_duration` |
| `ports.py` | `Runner`: the port of one process call |
| `fakes.py` | `FakeRunner`: the fake of `Runner` |
| `runner.py` | `SubprocessRunner`: the real `Runner`. The tool gets no standard input |
| `__init__.py` | The package marker |
| `tests/` | The tests of this feature, listed under "Tests" |

- **Frame order:** `extract_frames` sorts by the number in the file name. `frame_1000.jpg` comes after `frame_999.jpg`.
- **Rules:** A test never starts `ffmpeg`. Inject a fake runner.
- **Run:** `uv run pytest src/media -q`: runs the tests of this feature.
- **Map:** [src/AGENTS.md](../AGENTS.md) holds the feature map and the imports.

### Tests

| File | What it proves |
|---|---|
| `test_ffmpeg.py` | Tests with the real `ffmpeg` |
| `test_ffmpeg_runner.py` | Tests of `ffmpeg.py` with a fake runner |
| `test_runner_contract.py` | One contract test that runs on the fake and the real runner |
