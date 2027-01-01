"""The file to send."""

import pathlib
import shutil
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import BinaryIO


@dataclass(frozen=True, slots=True)
class LocalFile:
    """A private copy of the file, as it was when the run began.

    Attributes:
        name: The name of the file without its directory.
        raw: The copy, open at its beginning.
    """

    name: str
    raw: BinaryIO = field(repr=False)


@contextmanager
def copy_of(given: str) -> Iterator[LocalFile]:
    """Read a file once.

    What is sent is then what was read first, even when the file changes in
    between. The copy has no name that others could open, and it takes no memory.

    Args:
        given: The path the user wrote.

    Yields:
        The copy, which is deleted at the end.
    """
    path = pathlib.Path(given)
    with tempfile.TemporaryFile() as raw:
        with path.open("rb") as original:
            shutil.copyfileobj(original, raw)
        raw.seek(0)
        yield LocalFile(path.name, raw)
