import subprocess
from collections.abc import Sequence
from typing import Protocol, runtime_checkable


@runtime_checkable
class Runner(Protocol):
    def run(self, args: Sequence[str]) -> subprocess.CompletedProcess[str]: ...
