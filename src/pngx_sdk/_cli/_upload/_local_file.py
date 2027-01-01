"""The file to send."""

import hashlib
import io
import pathlib
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field
from typing import BinaryIO

from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure

_PORTION = 1024 * 1024


@dataclass(frozen=True, slots=True)
class LocalFile:
    """A private copy of the file, as it was when the run began.

    Attributes:
        name: The name of the file without its directory.
        sha256: The checksum of ``raw``.
        raw: The copy, open at its beginning.
    """

    name: str
    sha256: str
    raw: BinaryIO = field(repr=False)


@contextmanager
def copy_of(given: str) -> Iterator[LocalFile]:
    """Read a file once.

    What is sent is then what was checked, even when the file changes in
    between. The copy has no name that others could open, and it takes no memory.

    Args:
        given: The path the user wrote.

    Yields:
        The copy, which is deleted at the end.

    Raises:
        CliFailure: When the file cannot be read or is empty, or when the copy
            cannot be written.
    """
    path = pathlib.Path(given)
    with _private_copy(path) as raw:
        if not raw.tell():
            raise CliFailure(CliErrorCode.INVALID_VALUE, f"{path} is empty.")
        raw.seek(0)
        sha256 = hashlib.file_digest(raw, "sha256").hexdigest()
        raw.seek(0)
        yield LocalFile(path.name, sha256, raw)


def _private_copy(path: pathlib.Path) -> io.BufferedRandom:
    # Reading fails with a failure of its own, so what is left is about the copy.
    try:
        return _filled(tempfile.TemporaryFile(), path)
    except OSError as error:
        raise CliFailure(
            CliErrorCode.LOCAL_FILE,
            f"No temporary copy of {path} can be made: {error.strerror}. "
            "TMPDIR names the directory for it.",
        ) from None


def _filled(raw: io.BufferedRandom, path: pathlib.Path) -> io.BufferedRandom:
    try:
        _write(path, raw)
    except BaseException:
        # Closing would try to write the rest and fail once more.
        with suppress(OSError):
            raw.close()
        raise
    return raw


def _write(path: pathlib.Path, raw: io.BufferedRandom) -> None:
    for portion in _portions(path):
        raw.write(portion)
    raw.flush()


def _portions(path: pathlib.Path) -> Iterator[bytes]:
    try:
        yield from _read_portions(path)
    except OSError as error:
        raise _unreadable(path, f"cannot be read: {error.strerror}") from None


def _read_portions(path: pathlib.Path) -> Iterator[bytes]:
    # Opening a named pipe would wait for a writer.
    if path.exists() and not path.is_file():
        raise _unreadable(path, "is not a file")
    with path.open("rb") as original:
        while portion := original.read(_PORTION):
            yield portion


def _unreadable(path: pathlib.Path, reason: str) -> CliFailure:
    return CliFailure(CliErrorCode.LOCAL_FILE, f"{path} {reason}.")
