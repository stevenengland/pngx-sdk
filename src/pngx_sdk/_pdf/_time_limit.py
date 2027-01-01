"""A time limit for work that cannot be interrupted."""

import threading
import time
from collections.abc import Callable
from concurrent.futures import Future

# On Windows, Ctrl-C reaches the waiting thread only between two waits.
_WAIT_SECONDS = 0.1


def run_within[Found](seconds: float, work: Callable[[], Found]) -> Found:
    """Return what ``work`` returns, or give up on it.

    The work goes on in a daemon thread after the limit, because nothing can
    stop it. Such a thread does not keep the process alive.

    Args:
        seconds: How long to wait at most.
        work: What to do. Its exceptions are raised here.

    Returns:
        The result of ``work``.

    Raises:
        TimeoutError: When ``work`` has not finished in time.
    """
    outcome = Future[Found]()
    worker = threading.Thread(target=_settle, args=(outcome, work), daemon=True)
    deadline = time.monotonic() + seconds
    worker.start()
    while time.monotonic() < deadline:
        worker.join(_WAIT_SECONDS)
        if outcome.done():
            return outcome.result()
    raise TimeoutError


def _settle[Found](outcome: Future[Found], work: Callable[[], Found]) -> None:
    try:
        found = work()
    except Exception as error:
        outcome.set_exception(error)
    else:
        outcome.set_result(found)
