"""A small file that belongs to its owner alone."""

import os
import pathlib
import stat
import tempfile
from dataclasses import dataclass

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

    def replace_with(self, text: str) -> None:
        """Put a new file in the place of the earlier one in one step.

        Raises:
            OSError: When that fails. The earlier file is then still there.
        """
        directory = self.path.parent
        directory.mkdir(mode=_ONLY_THE_OWNER, parents=True, exist_ok=True)
        if self.has_modes:
            directory.chmod(_ONLY_THE_OWNER)
        # A temporary file has mode 0600 from the start.
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=directory, delete_on_close=False
        ) as temporary:
            temporary.write(text)
            temporary.close()
            os.replace(temporary.name, self.path)


def _open_without_waiting(path: str, flags: int) -> int:
    """Open a named pipe at once, which else waits for a program that writes.

    Windows has no such flag, and no named pipe in a directory.
    """
    return os.open(path, flags | getattr(os, "O_NONBLOCK", 0))
