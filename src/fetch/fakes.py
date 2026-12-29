from typing import Any


class FakeDownloader:
    def __init__(self, info: dict[str, Any], error: Exception | None = None) -> None:
        self.info = info
        self.error = error
        self.calls: list[tuple[str, bool]] = []

    def extract_info(self, url: str, download: bool = True) -> dict[str, Any]:
        self.calls.append((url, download))
        if self.error is not None:
            raise self.error
        return self.info
