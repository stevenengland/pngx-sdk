"""A bound on what one read unpacks.

A few kilobytes can unpack to gigabytes, and what is unpacked stays in memory.
"""

from pypdf.generic import StreamObject

from pngx_sdk._pdf._pdf_error import PdfError

# Far above any real document: thousands of full pages.
_MOST_BYTES = 200_000_000


class UnpackedBytes:
    """The one count of a read."""

    def __init__(self) -> None:
        self._count = 0

    def unpack(self, stream: StreamObject) -> None:
        """Unpack a stream and count it. The library finds it unpacked then.

        Args:
            stream: A stream that was not counted before.

        Raises:
            PdfError: When the read has unpacked too much.
        """
        self._count += len(stream.get_data())
        if self._count > _MOST_BYTES:
            raise PdfError(f"It unpacks to more than {_MOST_BYTES:,} bytes.")
