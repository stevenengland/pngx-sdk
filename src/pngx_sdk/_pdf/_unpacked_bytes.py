"""A bound on what one read unpacks.

A few kilobytes can unpack to gigabytes, and what is unpacked stays in memory.
"""

from pypdf.generic import StreamObject

from pngx_sdk._pdf._pdf_error import PdfError


class UnpackedBytes:
    """The one count of a read, for the pages and for the structure of the file."""

    def __init__(self, most: int) -> None:
        """Start to count.

        Args:
            most: How many bytes the read may unpack.
        """
        self._most = most
        self._count = 0

    def unpack(self, stream: StreamObject) -> None:
        """Unpack a stream and count it. The library finds it unpacked then.

        The library gives up on a single stream at 75,000,000 bytes, so a read
        never takes much more than its limit.

        Args:
            stream: A stream that was not counted before.

        Raises:
            PdfError: When the read has unpacked too much.
        """
        self.check()
        self._count += len(stream.get_data())
        self.check()

    def check(self) -> None:
        """Raise the error of ``unpack``, also when something has caught it before."""
        if self._count > self._most:
            raise PdfError(f"It unpacks to more than {self._most:,} bytes.")
