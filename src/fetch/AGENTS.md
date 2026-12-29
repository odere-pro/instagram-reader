---
description: "The download step: the Reel link, the Reel ID and the download with its login check."
tags: [agents, fetch]
timestamp: 2026-12-21T00:00:00Z
---

# fetch

**Bottom line:** `fetch` turns a Reel link into a `ReelInfo` and its files. It reads the cookies from the path in the settings.

## Why

The first step must fail with a clear cause when a Reel is private or the login is missing.

## How

| File | What it holds |
|---|---|
| `reel.py` | `reel_id`, `reel_url` and the error `BadReel` |
| `download.py` | `fetch_reel`, `YtDlpDownloader`, `build_options`, `is_login_wall` `error_text`, the logger `Silent` and the errors `LoginRequired` and `CookiesRefused` |
| `cookies.py` | `read_cookies`: the checked copy of the cookies file in memory, and the error `BadCookies` |
| `ports.py` | `Downloader`: the port of one download call |
| `fakes.py` | `FakeDownloader`: the fake of `Downloader` |
| `__init__.py` | The package marker |
| `tests/` | The tests of this feature, listed under "Tests" |

- **Post with more than one item:** `playlist_items` is `1`, so yt-dlp gets the first item only. The ID and the caption come from the post. The file and the duration come from the item.
- **Comments:** `viewer_comments` filters before the cut to `max_comments`. It leaves out the author, each repeat and a comment with no letter or digit. `evidence` removes the call word, because the speech can hold it.
- **Text:** `whole_text` puts U+FFFD in place of half an emoji. Without it, the write of the evidence file fails.
- **Rules:** A test never uses the network. Inject a fake downloader. Never print a cookie.
- **Run:** `uv run pytest src/fetch -q`: runs the tests of this feature.
- **Map:** [src/AGENTS.md](../AGENTS.md) holds the feature map and the imports.

### Tests

| File | What it proves |
|---|---|
| `test_reel.py` | Tests of the link rules |
| `test_download.py` | Tests of the download with a fake downloader |
| `test_comments.py` | Tests of the comments that count as a repeat |
| `test_downloader_contract.py` | One contract test that runs on the fake and `YtDlpDownloader` |
| `test_clips_and_comments.py` | Tests of a post with more than one clip and of the viewer comments |
| `test_cookies.py` | Tests of the expiry of a cookies line |
