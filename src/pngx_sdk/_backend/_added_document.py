"""A document right after its upload."""

from collections.abc import Sequence
from dataclasses import dataclass

from pngx_sdk._backend._document_copy import DocumentCopy
from pngx_sdk._backend._document_state import DocumentState


@dataclass(frozen=True, slots=True)
class AddedDocument:
    """What the server made of the file.

    Attributes:
        state: The metadata, with everything the server added.
        copies: Other documents with the same file that the token may see, those
            in the trash included.
    """

    state: DocumentState
    copies: Sequence[DocumentCopy]
