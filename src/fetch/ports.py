from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class Downloader(Protocol):
    def extract_info(self, url: str, download: bool = True) -> dict[str, Any]: ...
