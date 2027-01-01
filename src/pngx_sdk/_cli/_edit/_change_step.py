"""One part of a change, as the server takes it."""

from collections.abc import Sequence
from typing import Protocol

from pngx_sdk._backend._document_state import DocumentState
from pngx_sdk._backend._documents_port import DocumentsPort
from pngx_sdk._cli._changes._document_names import DocumentNames, References
from pngx_sdk._cli._changes._field_change import FieldChange


class ChangeStep(Protocol):
    """What one request changes, for one document or for many.

    A step only knows what the user asked for. What someone else changed in
    between is neither undone nor taken for a failure.
    """

    @property
    def in_bulk(self) -> bool:
        """Whether one request can take many documents."""
        ...

    def applied_to(self, state: DocumentState) -> DocumentState:
        """Return the document as it is after this step.

        A document that has the wanted state comes back equal.
        """
        ...

    def narrowed_to(self, state: DocumentState) -> "ChangeStep":
        """Return what of this step is to be sent for one document.

        Documents with equal results can share a request.
        """
        ...

    def changes(
        self, before: DocumentState, after: DocumentState, names: DocumentNames
    ) -> list[FieldChange]:
        """List the differences in what this step is about, and in nothing else."""
        ...

    def references(self, state: DocumentState) -> References:
        """Return the entries that ``changes`` may name."""
        ...

    async def send(self, documents: DocumentsPort, ids: Sequence[int]) -> None:
        """Send the request. A step that is not ``in_bulk`` takes one document."""
        ...


def is_settled(step: ChangeStep, state: DocumentState) -> bool:
    """Whether the document already is as the step wants it."""
    return step.applied_to(state) == state
