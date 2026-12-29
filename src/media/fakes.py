import subprocess
from collections.abc import Sequence


class FakeRunner:
    def __init__(self, results: Sequence[subprocess.CompletedProcess[str]]) -> None:
        self.results = list(results)
        self.calls: list[list[str]] = []

    def run(self, args: Sequence[str]) -> subprocess.CompletedProcess[str]:
        self.calls.append(list(args))
        return self.results.pop(0)
