"""Waiting for the server to finish something in the background."""

import asyncio
import time
from collections.abc import Awaitable, Callable

_PAUSE_SECONDS = 1.0


async def wait_until(
    is_done: Callable[[], Awaitable[bool]],
    limit_seconds: float,
    clock: Callable[[], float] = time.monotonic,
    pause: Callable[[float], Awaitable[object]] | None = None,
) -> bool:
    """Ask again and again until something is done or the time is up.

    It asks at once, then after each pause, and a last time when the limit is
    reached. A limit of 0 asks once.

    Args:
        is_done: Asks the server.
        limit_seconds: How long to wait at most, the last question not counted.
        clock: Returns the present time in seconds.
        pause: Waits for a number of seconds, ``asyncio.sleep`` by default.

    Returns:
        Whether it was done in time.
    """
    # Looked up at the call, so that a test of a command needs no real pause.
    sleep = pause or asyncio.sleep
    deadline = clock() + limit_seconds
    while not await is_done():
        remaining = deadline - clock()
        if remaining <= 0:
            return False
        await sleep(min(_PAUSE_SECONDS, remaining))
    return True
