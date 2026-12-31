"""Waiting asks again until something is done, and never sleeps in this test."""

import asyncio
from collections.abc import Awaitable, Callable

import pytest

from pngx_sdk._cli._changes._wait import (  # private-import-allow: no command shows its clock
    wait_until,
)


class _Clock:
    """Time that passes only while somebody waits."""

    def __init__(self) -> None:
        self.now = 100.0

    async def pause(self, seconds: float) -> None:
        self.now += seconds


def _done_at(clock: _Clock, moment: float) -> Callable[[], Awaitable[bool]]:
    async def is_done() -> bool:
        return clock.now >= moment

    return is_done


@pytest.mark.parametrize(
    ("needed_seconds", "limit", "done", "waited"),
    [
        (0, 120, True, 0),
        (9, 120, True, 9),
        (120, 120, True, 120),
        (121, 120, False, 120),
        (1, 0, False, 0),
        (2, 1.5, False, 1.5),
    ],
)
def test_it_waits_as_long_as_needed_and_no_longer_than_allowed(
    needed_seconds: float, limit: float, done: bool, waited: float
) -> None:
    clock = _Clock()
    start = clock.now

    finished = asyncio.run(
        wait_until(
            _done_at(clock, start + needed_seconds),
            limit,
            clock=lambda: clock.now,
            pause=clock.pause,
        )
    )

    assert (finished, clock.now - start) == (done, waited)
