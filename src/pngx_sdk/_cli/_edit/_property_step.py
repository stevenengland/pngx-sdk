"""Setting what a document has once: title, date, correspondent and type."""

from collections.abc import Sequence
from dataclasses import dataclass, replace

from pngx_sdk._backend._document_properties import DocumentProperties
from pngx_sdk._backend._document_state import DocumentState
from pngx_sdk._backend._documents_port import DocumentsPort
from pngx_sdk._backend._entry_kind import EntryKind
from pngx_sdk._cli._changes._document_names import DocumentNames, References
from pngx_sdk._cli._changes._field_change import FieldChange


@dataclass(frozen=True, slots=True)
class PropertyStep:
    """New properties. Those that are not named stay as they are."""

    properties: DocumentProperties

    @property
    def in_bulk(self) -> bool:
        """Each document needs a request of its own."""
        return False

    def applied_to(self, state: DocumentState) -> DocumentState:
        """Return the document with its new properties."""
        return replace(state, **self.properties)

    def narrowed_to(self, state: DocumentState) -> "PropertyStep":
        """Return the whole step. A value that is set again stays as it is."""
        return self

    def changes(
        self, before: DocumentState, after: DocumentState, names: DocumentNames
    ) -> list[FieldChange]:
        """List the named properties that differ."""
        old, new = names.properties(before), names.properties(after)
        return [
            FieldChange(name, old[name], new[name])
            for name in old
            if name in self.properties and old[name] != new[name]
        ]

    def references(self, state: DocumentState) -> References:
        """Return the correspondent and the type, if the step is about them."""
        referred = {
            EntryKind.CORRESPONDENTS: ("correspondent", state.correspondent),
            EntryKind.DOCUMENT_TYPES: ("document_type", state.document_type),
        }
        return {
            kind: frozenset((entry_id,))
            for kind, (name, entry_id) in referred.items()
            if name in self.properties and entry_id is not None
        }

    async def send(self, documents: DocumentsPort, ids: Sequence[int]) -> None:
        """Send the request for the one document in ``ids``."""
        await documents.update(ids[0], self.properties)
