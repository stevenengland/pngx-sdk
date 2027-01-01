"""The form that carries a new document to the server."""

import json
from collections.abc import AsyncIterator, Mapping
from dataclasses import dataclass, field
from http import HTTPMethod
from typing import BinaryIO, cast

import httpx

from pngx_sdk._backend._new_document import NewDocument

_FORM_HEADERS = ("Content-Type", "Content-Length")


@dataclass(frozen=True, slots=True)
class UploadForm:
    """A form with a file that never stands in memory as a whole.

    The form of ``pypaperless`` takes the bytes of the file. This one reads
    portions while it sends them.
    """

    headers: Mapping[str, str]
    _stream: httpx.AsyncByteStream = field(repr=False)

    @classmethod
    def of(cls, new: NewDocument, raw: BinaryIO) -> "UploadForm":
        """Prepare the form without reading the file.

        Args:
            new: What to tell the server about the file.
            raw: The file, open at its beginning.

        Returns:
            The form.
        """
        parts = {"document": (new.file_name, raw, "application/octet-stream")}
        # The address only completes the object. Nothing is sent to it.
        form = httpx.Request(
            HTTPMethod.POST, "http://localhost", data=_metadata_of(new), files=parts
        )
        headers = {header: form.headers[header] for header in _FORM_HEADERS}
        # A form can be read both ways, but httpx only declares one of them.
        return cls(headers, cast(httpx.AsyncByteStream, form.stream))

    async def portions(self) -> AsyncIterator[bytes]:
        """Read the form from beginning to end."""
        async for portion in self._stream:
            yield portion


def _metadata_of(new: NewDocument) -> dict[str, str | list[str]]:
    metadata = {
        # The server takes a title for a Jinja template.
        "title": new.title and new.title.replace("{", "{{ '{' }}"),
        "created": new.created and new.created.isoformat(),
        "correspondent": new.correspondent and str(new.correspondent),
        "document_type": new.document_type and str(new.document_type),
        "tags": list(map(str, new.tags)),
        "custom_fields": new.fields and json.dumps(dict(new.fields)),
    }
    return {name: given for name, given in metadata.items() if given}
