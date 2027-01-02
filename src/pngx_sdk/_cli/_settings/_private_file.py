"""A small file that belongs to its owner alone."""

import contextlib
import os
import pathlib
import stat
import tempfile
from collections.abc import Generator
from dataclasses import dataclass

from pngx_sdk._cli._settings._login_lock import only_one_run
from pngx_sdk._cli._settings._private_text import PrivateText

_ONLY_THE_OWNER = 0o700
_MOST_BYTES = 65536


@dataclass(frozen=True, slots=True)
class PrivateFile:
    """Reads and replaces the file, and knows its access rights.

    Attributes:
        path: Where the file belongs, whether or not it exists.
        has_modes: Whether the system knows POSIX file modes. Windows does
            not. There the rights of the user's profile directory apply.
    """

    path: pathlib.Path
    has_modes: bool

    def read(self) -> PrivateText:
        """Return the text of the file and who can read it.

        The file is opened once. What is checked is therefore what is read,
        even when another file takes its place in the meantime.

        Raises:
            OSError: When there is no file or it cannot be read.
            ValueError: When it is no small regular file, or holds no text.
        """
        with open(self.path, "rb", opener=_open_without_waiting) as opened:
            mode = os.fstat(opened.fileno()).st_mode
            if not stat.S_ISREG(mode):
                raise ValueError("no regular file")
            # The size can grow after any check, so the read has the limit.
            raw = opened.read(_MOST_BYTES + 1)
        if len(raw) > _MOST_BYTES:
            raise ValueError("no small file")
        is_shared = self.has_modes and bool(mode & (stat.S_IRWXG | stat.S_IRWXO))
        return PrivateText(raw.decode("utf-8"), is_shared)

    def make_directory(self) -> None:
        """Make the place of the file, which belongs to the owner alone as well.

        Raises:
            OSError: When that fails.
        """
        directory = self.path.parent
        directory.mkdir(mode=_ONLY_THE_OWNER, parents=True, exist_ok=True)
        if self.has_modes:
            directory.chmod(_ONLY_THE_OWNER)

    def changing(self) -> contextlib.AbstractContextManager[None]:
        """Keep other runs from changing the file. Reading needs no lock.

        The directory has to exist. Everything that decides about a change has
        to be read inside the block. The block must not wait for a person, the
        network or the keyring.
        """
        return only_one_run(self.path.with_suffix(".lock"))

    def replace_with(self, text: str) -> None:
        """Put a new file in the place of the earlier one in one step.

        Raises:
            OSError: When that fails. The earlier file is then still there.
        """
        with _temporary_file(self.path.parent) as (descriptor, temporary):
            with os.fdopen(descriptor, "w", encoding="utf-8") as opened:
                opened.write(text)
            os.replace(temporary, self.path)


@contextlib.contextmanager
def _temporary_file(directory: pathlib.Path) -> Generator[tuple[int, str], None, None]:
    """Offer the descriptor and the path of a file with mode 0600."""
    descriptor, path = tempfile.mkstemp(dir=directory)
    try:
        yield descriptor, path
    finally:
        # Nothing is left of it after a success. The new file is in place by
        # then, so a failure here must not look like one of the change.
        with contextlib.suppress(OSError):
            os.unlink(path)


def _open_without_waiting(path: str, flags: int) -> int:
    """Open a named pipe at once, which else waits for a program that writes.

    Windows has no such flag, and no named pipe in a directory.
    """
    return os.open(path, flags | getattr(os, "O_NONBLOCK", 0))
