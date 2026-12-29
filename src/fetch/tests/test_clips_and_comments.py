import logging
from pathlib import Path
from typing import Any

import pytest
from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError

from config.fakes import fake_settings
from fetch.download import build_options, fetch_reel
from fetch.fakes import FakeDownloader

pytestmark = pytest.mark.req("RS-03")

INFO = {
    "id": "abc123",
    "description": "Try #Widget and #deal_2 now #Widget",
    "uploader": "Test Author",
    "uploader_id": "test_author",
    "upload_date": "20250101",
    "duration": 12.5,
    "ext": "mp4",
    "comments": [
        {"text": "first", "author": "x"},
        {"text": "second", "author": "y"},
        {"text": "third", "author": "z"},
    ],
}


class Opener:
    def __init__(self, *outcomes: dict[str, Any] | Exception) -> None:
        self.outcomes = list(outcomes)
        self.options: list[dict[str, Any]] = []
        self.downloaders: list[FakeDownloader] = []

    def __call__(self, options: dict[str, Any]) -> FakeDownloader:
        self.options.append(options)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            downloader = FakeDownloader({}, error=outcome)
        else:
            downloader = FakeDownloader(outcome)
        self.downloaders.append(downloader)
        return downloader


def settings(cookies=None, max_comments=20):
    return fake_settings(cookies_path=cookies, max_comments=max_comments)


def carousel_entry(tmp_path: Path, name: str, **extra: Any) -> dict[str, Any]:
    entry = {key: INFO[key] for key in ("uploader", "uploader_id", "upload_date", "comments")}
    path = str(tmp_path / f"{name}.mp4")
    entry |= {"id": name, "ext": "mp4", "requested_downloads": [{"filepath": path}]}
    return entry | extra


def carousel(*entries: dict[str, Any] | None) -> dict[str, Any]:
    return {
        "_type": "playlist",
        "id": "post99",
        "description": "Two clips #Widget",
        "uploader": None,
        "entries": list(entries),
    }


def test_a_post_with_two_videos_gives_the_file_of_the_first(tmp_path: Path):
    first = carousel_entry(tmp_path, "clip1", duration=7.0, description="of the clip")
    raw = carousel(first, carousel_entry(tmp_path, "clip2", duration=9.0))
    info, video = fetch_reel("u", settings(), tmp_path, Opener(raw))
    assert video == tmp_path / "clip1.mp4"
    assert info.id == "post99"
    assert info.caption == "Two clips #Widget"
    assert info.duration_s == 7.0
    assert info.author_name == "Test Author"
    assert info.upload_date == "20250101"
    assert info.comments == ["first", "second", "third"]


def test_the_log_says_that_only_one_clip_is_read(tmp_path: Path, caplog):
    log = logging.getLogger("reel2spec")
    caplog.set_level(logging.INFO, logger="reel2spec")
    log.addHandler(caplog.handler)
    try:
        one = carousel(carousel_entry(tmp_path, "clip1"))
        fetch_reel("u", settings(), tmp_path, Opener(one))
        assert caplog.messages == []
        fetch_reel("u", settings(), tmp_path, Opener({**one, "playlist_count": 3}))
        assert caplog.messages == ["the post holds 3 items: only the first one is read"]
    finally:
        log.removeHandler(caplog.handler)


def test_a_post_with_two_videos_and_no_file_path_uses_the_id_of_the_clip(tmp_path: Path):
    first = carousel_entry(tmp_path, "clip1", requested_downloads=None)
    _, video = fetch_reel("u", settings(), tmp_path, Opener(carousel(None, first)))
    assert video == tmp_path / "clip1.mp4"


@pytest.mark.parametrize("entries", [(), (None,)])
def test_a_post_with_no_clip_is_a_download_error(tmp_path: Path, entries):
    with pytest.raises(DownloadError, match="No video formats found"):
        fetch_reel("u", settings(), tmp_path, Opener(carousel(*entries)))


def test_the_real_downloader_takes_one_clip_of_a_post(tmp_path: Path):
    clips = [
        {
            "_type": "video",
            "id": name,
            "title": name,
            "extractor": "made-up",
            "extractor_key": "MadeUp",
            "url": f"https://example.test/{name}.mp4",
            "ext": "mp4",
        }
        for name in ("clip1", "clip2")
    ]
    post = {"_type": "playlist", "id": "post99", "extractor": "made-up", "entries": clips}
    with YoutubeDL(build_options(tmp_path, None)) as downloader:
        raw = downloader.process_ie_result(
            {**post, "extractor_key": "MadeUp", "webpage_url": "https://example.test/p"},
            download=False,
        )
    assert [entry["id"] for entry in raw["entries"]] == ["clip1"]


def commented(*comments: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return {**INFO, **extra, "comments": list(comments)}


def test_repeated_comments_do_not_hide_a_correction(tmp_path: Path):
    calls = [{"text": text, "author": f"v{n}"} for n, text in enumerate(["AGENT", "agent!"] * 15)]
    raw = commented(*calls, {"text": "\U0001f525"}, {"text": "The limit is 5 GB, not 15 GB."})
    info, _ = fetch_reel("u", settings(), tmp_path, Opener(raw))
    assert info.comments == ["AGENT", "The limit is 5 GB, not 15 GB."]


@pytest.mark.parametrize(
    "own",
    [{"author": "Test_Handle"}, {"author": "renamed", "author_id": 32212557}],
)
def test_a_comment_of_the_author_is_no_viewer_comment(tmp_path: Path, own):
    raw = commented(
        {"text": "Link is here", **own},
        {"text": "It works", "author": "viewer", "author_id": "7"},
        channel="test_handle",
        uploader_id="32212557",
    )
    info, _ = fetch_reel("u", settings(), tmp_path, Opener(raw))
    assert info.comments == ["It works"]


def test_a_comment_with_no_author_stays_when_the_reel_names_no_author(tmp_path: Path):
    raw = commented({"text": "It works", "author": None}, uploader_id=None)
    info, _ = fetch_reel("u", settings(), tmp_path, Opener(raw))
    assert info.comments == ["It works"]


def test_half_an_emoji_does_not_stop_the_run(tmp_path: Path):
    raw = commented(
        {"text": "cut \ud83d here"},
        {"text": "whole \ud83d\ude00 here"},
        description="caption \ude00",
        uploader="Name \ud83d",
    )
    info, _ = fetch_reel("u", settings(), tmp_path, Opener(raw))
    assert info.model_dump_json().encode("utf-8")
    assert info.comments == ["cut \ufffd here", "whole \U0001f600 here"]
    assert info.caption == "caption \ufffd"
    assert info.author_name == "Name \ufffd"
