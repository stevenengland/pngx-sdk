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
        # The library may pass the object by its name as well.
        for found in (*stored, *named.values()):
            if isinstance(found, StreamObject) and _is_structure(found):
                self._unpacked_bytes.unpack(found)
        return super().cache_indirect_object(generation, idnum, *stored, **named)


def _is_structure(stream: StreamObject) -> bool:
    return str(entry(stream, "/Type")) in _STRUCTURE
