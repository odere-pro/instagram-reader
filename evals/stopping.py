import time
from collections.abc import Callable, Iterator
from contextlib import closing
from threading import Event
from typing import Any

from gateway.llm import local_client


class TimeIsOver(RuntimeError):
    pass


def go_on(stop: Event) -> None:
    if stop.is_set():
        raise TimeIsOver("the time of the case is over")


class StoppingClient:
    def __init__(
        self,
        stop: Event,
        limit_s: float,
        connect: Callable[..., Any] = local_client,
        now: Callable[[], float] = time.monotonic,
    ) -> None:
        self._stop = stop
        self._connect = connect
        self._now = now
        self._end_s = now() + limit_s

    def chat(self, **kwargs: Any) -> Iterator[Any]:
        go_on(self._stop)
        left_s = self._end_s - self._now()
        if left_s <= 0:
            raise TimeIsOver("the time of the case is over")
        with closing(self._connect(timeout=left_s).chat(**kwargs)) as stream:
            for chunk in stream:
                go_on(self._stop)
                yield chunk
