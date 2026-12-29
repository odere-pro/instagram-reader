import logging
from pathlib import Path
from typing import Any

import pytest
from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError

from config.fakes import fake_settings
from fetch.cookies import BadCookies
from fetch.download import CookiesRefused, LoginRequired, build_options, fetch_reel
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


COOKIES = (
    "# Netscape HTTP Cookie File\n"
    ".example.test\tTRUE\t/\tTRUE\t1999999999\tname\tmade-up\n"
)
WALLS = [
    "Login required",
    "HTTP Error 401: Unauthorized",
    "LOGIN",
    "[Instagram] abc: This content is only for registered users. Use --cookies to sign in",
    "[Instagram] abc: Instagram sent an empty media response. Use --cookies to sign in",
]


def cookies_file(tmp_path: Path, text: str = COOKIES) -> Path:
    path = tmp_path / "cookies.txt"
    path.write_text(text)
    return path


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


def test_first_try_has_no_cookies(tmp_path: Path):
    opener = Opener(INFO)
    info, path = fetch_reel("https://x/reel/1", settings(), tmp_path, opener)
    assert len(opener.options) == 1
    assert "cookiefile" not in opener.options[0]
    assert info.id == "abc123"
    assert path == tmp_path / "abc123.mp4"


def test_the_download_asks_for_the_file(tmp_path: Path):
    opener = Opener(INFO)
    fetch_reel("https://x/reel/1", settings(), tmp_path, opener)
    assert opener.downloaders[0].calls == [("https://x/reel/1", True)]


def test_options(tmp_path: Path):
    opener = Opener(INFO)
    fetch_reel("u", settings(), tmp_path, opener)
    options = opener.options[0]
    assert options["sleep_interval_requests"] == 2
    assert options["getcomments"] is True


@pytest.mark.parametrize("message", WALLS)
def test_login_wall_retries_once_with_cookies(tmp_path: Path, message):
    cookies = cookies_file(tmp_path)
    opener = Opener(DownloadError(message), INFO)
    fetch_reel("u", settings(cookies), tmp_path, opener)
    assert len(opener.options) == 2
    assert opener.options[1]["cookiefile"].getvalue() == COOKIES


def test_a_second_wall_says_that_the_cookies_are_refused(tmp_path: Path):
    opener = Opener(DownloadError("login"), DownloadError("login"))
    with pytest.raises(CookiesRefused):
        fetch_reel("u", settings(cookies_file(tmp_path)), tmp_path, opener)
    assert len(opener.options) == 2


def test_another_error_of_the_second_try_propagates(tmp_path: Path):
    opener = Opener(DownloadError("login"), DownloadError("boom"))
    with pytest.raises(DownloadError, match="boom"):
        fetch_reel("u", settings(cookies_file(tmp_path)), tmp_path, opener)


@pytest.mark.parametrize(
    "message",
    ["[Instagram] Dh401cDEfGh: HTTP Error 500", "[Instagram] DhloginEfGh: HTTP Error 404"],
)
def test_the_id_of_the_reel_is_no_login_wall(tmp_path: Path, message):
    opener = Opener(DownloadError(message), INFO)
    with pytest.raises(DownloadError):
        fetch_reel("u", settings(cookies_file(tmp_path)), tmp_path, opener)
    assert len(opener.options) == 1


BAD_LINES = {
    "spaces": ".example.test TRUE / TRUE 1999999999 name made-up-secret",
    "no leading dot": "example.test\tTRUE\t/\tTRUE\t1999999999\tname\tmade-up-secret",
    "bad time": ".example.test\tTRUE\t/\tTRUE\tsoon\tname\tmade-up-secret",
    "bad flag": ".example.test\tyes\t/\tTRUE\t1999999999\tname\tmade-up-secret",
}


@pytest.mark.req("RS-19")
@pytest.mark.parametrize("line", BAD_LINES.values(), ids=BAD_LINES.keys())
def test_a_bad_cookies_line_is_named_by_its_number_only(tmp_path: Path, line, capsys):
    cookies = cookies_file(tmp_path, f"# Netscape HTTP Cookie File\n{line}\n")
    with pytest.raises(BadCookies) as caught:
        fetch_reel("u", settings(cookies), tmp_path, Opener(DownloadError("login"), INFO))
    assert "line 2" in str(caught.value)
    assert "made-up-secret" not in str(caught.value)
    printed = capsys.readouterr()
    assert "made-up-secret" not in printed.out + printed.err


@pytest.mark.req("RS-19")
def test_a_cookies_file_that_is_no_text_or_is_gone_is_refused(tmp_path: Path):
    binary = tmp_path / "binary.txt"
    binary.write_bytes(b"\xff\xfe\x00")
    for path in (binary, tmp_path / "gone.txt"):
        with pytest.raises(BadCookies):
            build_options(tmp_path, path)


@pytest.mark.req("RS-19")
def test_the_downloader_reads_the_cookies_and_leaves_the_file_as_it_is(tmp_path: Path, capsys):
    text = f"{COOKIES}#HttpOnly_.example.test\tTRUE\t/\tTRUE\t0\tother\tmade-up\n# my note\n"
    cookies = cookies_file(tmp_path, text)
    with YoutubeDL(build_options(tmp_path, cookies)) as downloader:
        assert {cookie.name for cookie in downloader.cookiejar} == {"name", "other"}
    assert cookies.read_text() == text
    assert capsys.readouterr().err == ""


def test_login_wall_without_cookies_raises(tmp_path: Path):
    opener = Opener(DownloadError("login required"))
    with pytest.raises(LoginRequired):
        fetch_reel("u", settings(), tmp_path, opener)
    assert len(opener.options) == 1


def test_other_error_propagates_without_retry(tmp_path: Path):
    opener = Opener(DownloadError("boom"))
    with pytest.raises(DownloadError):
        fetch_reel("u", settings(tmp_path / "c.txt"), tmp_path, opener)
    assert len(opener.options) == 1


def test_hashtags_from_caption(tmp_path: Path):
    info, _ = fetch_reel("u", settings(), tmp_path, Opener(INFO))
    assert info.hashtags == ["#Widget", "#deal_2", "#Widget"]
    assert info.caption == INFO["description"]


def test_comments_text_only_and_capped(tmp_path: Path):
    info, _ = fetch_reel("u", settings(max_comments=2), tmp_path, Opener(INFO))
    assert info.comments == ["first", "second"]


def test_metadata(tmp_path: Path):
    info, _ = fetch_reel("u", settings(), tmp_path, Opener(INFO))
    assert info.author_name == "Test Author"
    assert info.author_handle == "test_author"
    assert info.upload_date == "20250101"
    assert info.duration_s == 12.5
    assert info.url == "u"


def test_handle_comes_from_the_channel_name(tmp_path: Path):
    raw = {**INFO, "uploader_id": "32212557", "channel": "test_author_x"}
    info, _ = fetch_reel("https://x/reel/1", settings(), tmp_path, Opener(raw))
    assert info.author_handle == "test_author_x"


def test_handle_falls_back_to_the_uploader_id(tmp_path: Path):
    info, _ = fetch_reel("https://x/reel/1", settings(), tmp_path, Opener(INFO))
    assert info.author_handle == "test_author"


def test_download_shows_no_progress_bar(tmp_path: Path):
    opener = Opener(INFO)
    fetch_reel("https://x/reel/1", settings(), tmp_path, opener)
    assert opener.options[0]["noprogress"] is True


def test_the_downloader_prints_no_error_line_of_its_own(tmp_path: Path, capsys) -> None:
    downloader = YoutubeDL(build_options(tmp_path, None))
    with pytest.raises(DownloadError, match="No video formats found"):
        downloader.report_error("No video formats found!")
    downloader.report_warning("a warning")
    printed = capsys.readouterr()
    assert printed.out == ""
    assert printed.err == ""


def test_a_dropped_connection_is_tried_again(tmp_path: Path):
    opener = Opener(INFO)
    fetch_reel("u", settings(), tmp_path, opener)
    assert opener.options[0]["retries"] == 10
    assert opener.options[0]["fragment_retries"] == 10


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
