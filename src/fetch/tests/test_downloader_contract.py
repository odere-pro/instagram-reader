from typing import Any

import pytest
from yt_dlp.utils import DownloadError

from fetch.download import YtDlpDownloader, build_options
from fetch.fakes import FakeDownloader
from fetch.ports import Downloader

pytestmark = pytest.mark.req("RS-25")

URL = "https://example.invalid/none"


@pytest.fixture(params=["fake", "real"])
def failing(request: pytest.FixtureRequest, tmp_path) -> Downloader:
    if request.param == "fake":
        return FakeDownloader({}, error=DownloadError("unsupported"))
    return YtDlpDownloader({**build_options(tmp_path, None), "allowed_extractors": ["instagram"]})


def test_extract_info_fails_with_a_download_error(failing: Downloader) -> None:
    with pytest.raises(DownloadError):
        failing.extract_info(URL)
    with pytest.raises(DownloadError):
        failing.extract_info(URL, download=False)


def test_the_fake_gives_its_info_and_records_each_call() -> None:
    info: dict[str, Any] = {"id": "abc"}
    fake = FakeDownloader(info)
    assert fake.extract_info("u") == info
    assert fake.extract_info("v", download=False) == info
    assert fake.calls == [("u", True), ("v", False)]
