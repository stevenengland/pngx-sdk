"""Writing a file completely or not at all."""

import os
import pathlib
import shutil
import tempfile
from contextlib import ExitStack

from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure


def save_file(raw: bytes, target: pathlib.Path, *, overwrite: bool) -> None:
    """Write a file without touching any other one.

    Args:
        raw: The complete file.
        target: Where it belongs. The directory has to exist.
        overwrite: Whether an existing file may be replaced. A symbolic link is
            replaced itself. The file it points to stays as it is.

    Raises:
        CliFailure: When the target exists or cannot be written. An existing
            file is then unchanged, and no part of the new one is left.
    """
    try:
        _write(raw, target, overwrite=overwrite)
    except FileExistsError:
        raise CliFailure(
            CliErrorCode.LOCAL_FILE,
            f"{target} already exists. Use --overwrite to replace it.",
        ) from None
    except OSError as error:
        raise CliFailure(
            CliErrorCode.LOCAL_FILE, f"{target} cannot be written: {error.strerror}."
        ) from None


def _write(raw: bytes, target: pathlib.Path, *, overwrite: bool) -> None:
    try:
        _create(raw, target)
    except FileExistsError:
        if not overwrite:
            raise
        _replace(raw, target)


def _create(raw: bytes, target: pathlib.Path) -> None:
    with ExitStack() as cleanup:
        # "x" creates the file or fails, and it follows no symbolic link. A
        # check beforehand would miss a file that appears after it.
        with target.open("xb") as created:
            cleanup.callback(target.unlink)
            created.write(raw)
        cleanup.pop_all()


def _replace(raw: bytes, target: pathlib.Path) -> None:
    # Only the user may enter this directory, so nobody else reads the file
    # before it has the access rights of the old one.
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".pngx-") as private:
        complete = pathlib.Path(private, target.name)
        _create(raw, complete)
        if target.is_file():
            shutil.copymode(target, complete)
        os.replace(complete, target)
