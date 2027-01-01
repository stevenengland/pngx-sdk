"""The file to send."""

import hashlib
import pathlib
import shutil
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import BinaryIO

from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure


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
        CliFailure: When the file cannot be read or is empty.
    """
    with tempfile.TemporaryFile() as raw:
        path = pathlib.Path(given)
        try:
            _copy(path, raw)
        except OSError as error:
            raise _unreadable(path, f"cannot be read: {error.strerror}") from None
        if not raw.tell():
            raise CliFailure(CliErrorCode.INVALID_VALUE, f"{path} is empty.")
        raw.seek(0)
        sha256 = hashlib.file_digest(raw, "sha256").hexdigest()
        raw.seek(0)
        yield LocalFile(path.name, sha256, raw)


def _copy(path: pathlib.Path, raw: BinaryIO) -> None:
    # Opening a named pipe would wait for a writer.
    if path.exists() and not path.is_file():
        raise _unreadable(path, "is not a file")
    with path.open("rb") as original:
        shutil.copyfileobj(original, raw)


def _unreadable(path: pathlib.Path, reason: str) -> CliFailure:
    return CliFailure(CliErrorCode.LOCAL_FILE, f"{path} {reason}.")
