"""Where the files of one run go."""

import os
import pathlib
from dataclasses import dataclass

from pngx_sdk._backend._document_file import DocumentFile
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._download._file_name import name_with_id, safe_file_name
from pngx_sdk._cli._download._save_file import save_file


@dataclass(frozen=True, slots=True)
class Destination:
    """The directory or file that the user named, for one or several documents.

    Attributes:
        output: A directory, or the file to write for one document.
        overwrite: Whether an existing file may be replaced.
        for_several: Whether the run saves several documents. Each name then
            has the id of its document, so no file replaces one of another.
    """

    output: str
    overwrite: bool
    for_several: bool

    def check(self) -> None:
        """Refuse a place that cannot take the files, before any request.

        Raises:
            CliFailure: When several files have no directory to go into.
        """
        if self.for_several and not os.path.isdir(self.output):
            raise CliFailure(
                CliErrorCode.USAGE,
                f"--output {self.output} is not a directory that exists. "
                "Several files need one.",
            )

    def save(self, fetched: DocumentFile, document_id: int) -> pathlib.Path:
        """Write the file of one document.

        Args:
            fetched: The file as the server sent it.
            document_id: Id of its document.

        Returns:
            The absolute path of the file.

        Raises:
            CliFailure: When the file exists or cannot be written.
        """
        name = safe_file_name(fetched.name, f"document-{document_id}")
        if self.for_several:
            name = name_with_id(name, document_id)
        target = self._target(name)
        save_file(fetched.raw, target, overwrite=self.overwrite)
        return target.absolute()

    def _target(self, name: str) -> pathlib.Path:
        # Without the second test, a directory that is missing would become a file.
        separators = ("/", os.sep)
        if os.path.isdir(self.output) or self.output.endswith(separators):
            return pathlib.Path(self.output, name)
        return pathlib.Path(self.output)
