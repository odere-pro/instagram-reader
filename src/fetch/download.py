import logging
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError

from config.settings import Settings
from fetch.cookies import read_cookies
from fetch.ports import Downloader
from kernel.models import ReelInfo

LOG = logging.getLogger("reel2spec")
HASHTAG = re.compile(r"#\w+")
ERROR_ID = re.compile(r"\[[^\]]*\] [\w-]+: ")
WALL_MARKS = ("--cookies", "login", "http error 401")
NOT_LETTERS = re.compile(r"[^\w]+")
RETRIES = 10
FIRST_CLIP = "1"
NO_CLIP = "No video formats found in this post"


class LoginRequired(Exception):
    pass


class CookiesRefused(LoginRequired):
    pass


class Silent:
    def debug(self, message: str) -> None:
        return None

    def warning(self, message: str) -> None:
        return None

    def error(self, message: str) -> None:
        return None


class YtDlpDownloader:
    def __init__(self, options: dict[str, Any]) -> None:
        self.options = options

    def extract_info(self, url: str, download: bool = True) -> dict[str, Any]:
        with YoutubeDL(self.options) as ydl:
            return ydl.extract_info(url, download=download)


def error_text(error: DownloadError) -> str:
    return ERROR_ID.sub("", str(error), count=1).lower()


def is_login_wall(error: DownloadError) -> bool:
    text = error_text(error)
    return any(mark in text for mark in WALL_MARKS)


def build_options(work_dir: Path, cookies: Path | None) -> dict[str, Any]:
    options: dict[str, Any] = {
        "outtmpl": str(work_dir / "%(id)s.%(ext)s"),
        "sleep_interval_requests": 2,
        "retries": RETRIES,
        "fragment_retries": RETRIES,
        "playlist_items": FIRST_CLIP,
        "getcomments": True,
        "quiet": True,
        "noprogress": True,
        "no_warnings": True,
        "logger": Silent(),
    }
    if cookies is not None:
        options["cookiefile"] = read_cookies(cookies)
    return options


def whole_text(value: str | None) -> str:
    return (value or "").encode("utf-16", "surrogatepass").decode("utf-16", "replace")


def names(*values: object) -> set[str]:
    return {str(value).lower() for value in values if value}


def viewer_comments(raw: dict[str, Any]) -> list[str]:
    author = names(raw.get("channel"), raw.get("uploader_id"))
    kept: dict[str, str] = {}
    for comment in raw.get("comments") or []:
        text = whole_text(comment.get("text"))
        key = NOT_LETTERS.sub("", text).lower()
        if key and not author & names(comment.get("author"), comment.get("author_id")):
            kept.setdefault(key, text)
    return list(kept.values())


def first_clip(raw: dict[str, Any]) -> dict[str, Any]:
    if "entries" not in raw:
        return raw
    clip = next((entry for entry in raw["entries"] or [] if entry), None)
    if clip is None:
        raise DownloadError(NO_CLIP)
    count = raw.get("playlist_count") or len(raw["entries"])
    if count > 1:
        LOG.warning("the post holds %s items: only the first one is read", count)
    return clip


def video_path(clip: dict[str, Any], work_dir: Path) -> Path:
    downloads = clip.get("requested_downloads") or []
    if downloads and downloads[0].get("filepath"):
        return Path(downloads[0]["filepath"])
    return work_dir / f"{clip['id']}.{clip.get('ext', 'mp4')}"


def to_reel_info(url: str, raw: dict[str, Any], max_comments: int) -> ReelInfo:
    caption = whole_text(raw.get("description"))
    return ReelInfo(
        id=str(raw["id"]),
        url=url,
        caption=caption,
        hashtags=HASHTAG.findall(caption),
        author_name=whole_text(raw.get("uploader")),
        author_handle=raw.get("channel") or raw.get("uploader_id") or "",
        upload_date=raw.get("upload_date") or "",
        duration_s=float(raw.get("duration") or 0),
        comments=viewer_comments(raw)[:max_comments],
    )


def with_cookies(
    url: str,
    cookies: Path,
    work_dir: Path,
    open_one: Callable[[dict[str, Any]], Downloader],
) -> dict[str, Any]:
    try:
        return open_one(build_options(work_dir, cookies)).extract_info(url)
    except DownloadError as error:
        if not is_login_wall(error):
            raise
        raise CookiesRefused("Instagram asks for a login also with the cookies file.") from error


def fetch_reel(
    url: str,
    settings: Settings,
    work_dir: Path,
    open_downloader: Callable[[dict[str, Any]], Downloader] | None = None,
) -> tuple[ReelInfo, Path]:
    open_one = open_downloader or YtDlpDownloader
    try:
        raw = open_one(build_options(work_dir, None)).extract_info(url)
    except DownloadError as error:
        if not is_login_wall(error):
            raise
        if settings.cookies_path is None:
            raise LoginRequired(
                "Instagram asks for a login. Pass --cookies or set REEL2SPEC_COOKIES."
            ) from error
        raw = with_cookies(url, settings.cookies_path, work_dir, open_one)
    clip = first_clip(raw)
    post = {**clip, **{name: value for name, value in raw.items() if value}}
    return to_reel_info(url, post, settings.max_comments), video_path(clip, work_dir)
