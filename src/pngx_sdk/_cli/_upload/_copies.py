"""Documents that hold the same file already."""

from collections.abc import Sequence

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._document_copy import DocumentCopy
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backend._master_data_entry import MasterDataEntry
from pngx_sdk._backend._uploads_port import UploadsPort
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure


async def refuse_known_file(uploads: UploadsPort, sha256: str) -> None:
    """Stop when the archive has the file.

    Args:
        uploads: Where to look.
        sha256: The checksum of the file.

    Raises:
        CliFailure: When a document has this checksum.
        BackendError: Also when the token may not read documents. The file could
            then be compared with nothing.
    """
    try:
        copies = await uploads.find_copies(sha256)
    except BackendError as error:
        if error.kind is not ErrorKind.FORBIDDEN:
            raise
        raise BackendError(
            error.kind,
            "The API token may not read documents, so nobody knows whether the "
            "archive has this file. --allow-duplicate sends it without a check.",
        ) from None
    if copies:
        raise CliFailure(
            CliErrorCode.ALREADY_EXISTS,
            f"The archive has this file already: {list_copies(copies)}. "
            "--allow-duplicate sends it anyway.",
            existing=MasterDataEntry(copies[0].id, copies[0].title),
        )


def list_copies(copies: Sequence[DocumentCopy]) -> str:
    """Name the documents in one sentence."""
    return ", ".join(
        f"document {copy.id} {copy.title!r}{' in the trash' if copy.in_trash else ''}"
        for copy in copies
    )
