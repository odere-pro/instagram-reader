from datetime import UTC, datetime

import pytest

from kernel.clock import SystemClock
from kernel.fakes import FixedClock
from kernel.ports import Clock

pytestmark = pytest.mark.req("RS-25")

AT = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)


@pytest.fixture(params=["fake", "real"])
def clock(request: pytest.FixtureRequest) -> Clock:
    return FixedClock(AT) if request.param == "fake" else SystemClock()


def test_now_gives_an_aware_datetime(clock: Clock) -> None:
    moment = clock.now()
    assert isinstance(moment, datetime)
    assert moment.tzinfo is not None
    assert moment.utcoffset() is not None


def test_now_does_not_go_back(clock: Clock) -> None:
    assert clock.now() <= clock.now()


def test_the_fixed_clock_gives_its_moment() -> None:
    assert FixedClock(AT).now() == AT
