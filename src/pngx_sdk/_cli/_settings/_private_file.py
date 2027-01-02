"""A small file that belongs to its owner alone."""

import os
import pathlib
import stat
import tempfile
from dataclasses import dataclass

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

    def is_shared(self) -> bool:
        """Whether other users have any right to the file.

        Raises:
            OSError: When there is no file, or nobody can look at it.
        """
        mode = self.path.stat().st_mode
        return self.has_modes and bool(mode & (stat.S_IRWXG | stat.S_IRWXO))

    def read(self) -> str:
        """Return the text of the file.

        Raises:
            OSError: When there is no file or it cannot be read.
            ValueError: When it is no small regular file, or holds no text.
        """
        status = self.path.stat()
        # Opening a named pipe waits for a program that writes into it.
        if not stat.S_ISREG(status.st_mode) or status.st_size > _MOST_BYTES:
            raise ValueError("no small regular file")
        return self.path.read_text(encoding="utf-8")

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
