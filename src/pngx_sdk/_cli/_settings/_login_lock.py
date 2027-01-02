"""Lets only one run of ``pngx`` at a time change the stored login."""

import contextlib
import os
import pathlib
import sys
import time
from collections.abc import Generator

from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure

if sys.platform == "win32":
    import msvcrt

    def _lock_or_fail(descriptor: int) -> None:
        msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)

    def _unlock(descriptor: int) -> None:
        msvcrt.locking(descriptor, msvcrt.LK_UNLCK, 1)

else:
    import fcntl

    def _lock_or_fail(descriptor: int) -> None:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def _unlock(descriptor: int) -> None:
        fcntl.flock(descriptor, fcntl.LOCK_UN)


# Ten seconds. Another run holds the lock for a moment only.
_ATTEMPTS = 100
_PAUSE_SECONDS = 0.1
_ONLY_THE_OWNER = 0o600


@contextlib.contextmanager
def only_one_run(lock_file: pathlib.Path) -> Generator[None, None, None]:
    """Keep every other run out of the block.

    The system takes the lock away when the process ends, in whatever way. The
    file therefore stays where it is and means nothing by itself. Deleting it
    would let two runs hold the lock of two files at the same place.

    Args:
        lock_file: The file to lock. Its directory has to exist. It is never
            replaced, other than the login next to it.

    Raises:
        CliFailure: When the file cannot be locked, or when another run holds
            the lock for too long.
    """
    with _opened(lock_file) as descriptor:
        _wait_for_lock(descriptor, lock_file)
        try:
            yield
        finally:
            # Closing the file ends the lock too, on Windows a little later.
            with contextlib.suppress(OSError):
                _unlock(descriptor)


@contextlib.contextmanager
def _opened(lock_file: pathlib.Path) -> Generator[int, None, None]:
    try:
        descriptor = os.open(lock_file, os.O_RDWR | os.O_CREAT, _ONLY_THE_OWNER)
    except OSError:
        raise _no_lock(lock_file) from None
    try:
        yield descriptor
    finally:
        # The change is made by then. Nothing here may look like its failure.
        with contextlib.suppress(OSError):
            os.close(descriptor)


def _wait_for_lock(descriptor: int, lock_file: pathlib.Path) -> None:
    for _ in range(_ATTEMPTS):
        try:
            return _lock_or_fail(descriptor)
        except (BlockingIOError, PermissionError):
            # Windows reports a lock of another process as a missing right.
            time.sleep(_PAUSE_SECONDS)
        except OSError:
            raise _no_lock(lock_file) from None
    raise CliFailure(
        CliErrorCode.LOCAL_FILE,
        "Another run of pngx is changing the stored login and does not finish. "
        f"It holds {lock_file}. The stored login stays as it is.",
    )


def _no_lock(lock_file: pathlib.Path) -> CliFailure:
    return CliFailure(
        CliErrorCode.LOCAL_FILE,
        f"{lock_file} cannot be locked, so the stored login stays as it is. That file "
        "is empty and may be deleted when no other run of pngx is active. If that does "
        "not help, check the access rights of its directory, and whether the file "
        "system has locks.",
    )
