"""The reader of the library, with a count of what it unpacks by itself."""

import io

from pypdf import PdfReader
from pypdf.generic import PdfObject, StreamObject

from pngx_sdk._pdf._page_parts import entry
from pngx_sdk._pdf._unpacked_bytes import UnpackedBytes

# Streams that hold other objects, or the index of the file.
_STRUCTURE = ("/ObjStm", "/XRef")


class CountingReader(PdfReader):
    """Opens a file and counts the streams that hold its structure.

    The library unpacks them when it opens the file and whenever it needs an
    object out of one. It announces each object before it uses it.
    """

    def __init__(self, raw: bytes, unpacked: UnpackedBytes) -> None:
        """Open a file.

        Args:
            raw: The complete file.
            unpacked: The count of the read.
        """
        # The base class reads the index at once.
        self._unpacked_bytes = unpacked
        super().__init__(io.BytesIO(raw))

    def cache_indirect_object(
        self,
        generation: int,
        idnum: int,
        *stored: PdfObject | None,
        **named: PdfObject | None,
    ) -> PdfObject | None:
        """Count a stream of the structure before the library unpacks it."""
        cached = super().cache_indirect_object(generation, idnum, *stored, **named)
        # Not earlier: an entry of the stream can refer to the stream itself, and
        # a look at it then loads the stream again and again.
        if isinstance(cached, StreamObject):
            self._count_structure(cached, (generation, idnum))
        return cached

    def _count_structure(self, stream: StreamObject, key: tuple[int, int]) -> None:
        try:
            if _is_structure(stream):
                self._unpacked_bytes.unpack(stream)
        except Exception:
            # The library can pass over the error and go on. It must not find
            # the stream again and unpack it without the count.
            self.resolved_objects.pop(key, None)
            raise


def _is_structure(stream: StreamObject) -> bool:
    return str(entry(stream, "/Type")) in _STRUCTURE
