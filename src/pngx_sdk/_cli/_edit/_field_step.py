"""Setting and removing custom fields."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from pngx_sdk._backend._custom_field import CustomField
from pngx_sdk._backend._custom_field_type import CustomFieldType
from pngx_sdk._backend._document_state import DocumentState
from pngx_sdk._backend._documents_port import DocumentsPort
from pngx_sdk._backend._field_value import FieldValue
from pngx_sdk._cli._changes._custom_field_change import custom_field_change
from pngx_sdk._cli._changes._document_names import DocumentNames, References
from pngx_sdk._cli._changes._field_change import FieldChange


@dataclass(frozen=True, slots=True)
class FieldStep:
    """Custom fields to set and to remove. The other fields of a document stay.

    Attributes:
        definitions: The fields this step is about, by id.
        assign: The new values by id of the field.
    """

    definitions: Mapping[int, CustomField]
    assign: Mapping[int, FieldValue]

    @property
    def in_bulk(self) -> bool:
        """One request takes all documents that need the same."""
        return True

    @property
    def changes_links(self) -> bool:
        """Whether a link field is among them, which can write other documents."""
        return any(
            field.data_type == CustomFieldType.DOCUMENT_LINK
            for field in self.definitions.values()
        )

    @property
    def linked_documents(self) -> frozenset[int]:
        """The documents that the new values link to."""
        lists = [stored for stored in self.assign.values() if isinstance(stored, list)]
        return frozenset[int]().union(*lists)

    def unlinked_documents(self, state: DocumentState) -> frozenset[int]:
        """The documents that lose their link back when a field is removed.

        The server writes them and asks for no right to do so. A link that is
        replaced or emptied leaves them as they are.
        """
        removed = [
            state.fields.get(field_id)
            for field_id in self.definitions
            if field_id not in self.assign
        ]
        lists = [stored for stored in removed if isinstance(stored, list)]
        return frozenset[int]().union(*lists)

    def applied_to(self, state: DocumentState) -> DocumentState:
        """Return the document with its new fields.

        A value that means the same as the new one stays as it is stored.
        """
        kept = {
            field_id: stored
            for field_id, stored in state.fields.items()
            if field_id not in self.definitions
            or (field_id in self.assign and _same(stored, self.assign[field_id]))
        }
        return replace(state, fields={**self.assign, **kept})

    def narrowed_to(self, state: DocumentState) -> "FieldStep":
        """Return the step with only the fields that change on this document.

        The server writes whatever it is sent, and a document link that is
        written again may come back in another order.
        """
        after = self.applied_to(state)
        changed = [
            field_id
            for field_id in self.definitions
            if _held(state, field_id) != _held(after, field_id)
        ]
        return FieldStep(
            definitions={each: self.definitions[each] for each in changed},
            assign={each: self.assign[each] for each in changed if each in self.assign},
        )

    def changes(
        self, before: DocumentState, after: DocumentState, names: DocumentNames
    ) -> list[FieldChange]:
        """List the fields whose stored values differ."""
        return [
            custom_field_change(field, before.fields, after.fields)
            for field_id, field in self.definitions.items()
            if _held(before, field_id) != _held(after, field_id)
        ]

    def references(self, state: DocumentState) -> References:
        """Return nothing, because the step knows its fields."""
        return {}

    async def send(self, documents: DocumentsPort, ids: Sequence[int]) -> None:
        """Send one request for the documents in ``ids``."""
        remove = [each for each in self.definitions if each not in self.assign]
        await documents.modify_fields(ids, assign=self.assign, remove=remove)


def _held(state: DocumentState, field_id: int) -> tuple[bool, FieldValue]:
    """Return whether the document has the field, and what it stores there."""
    return field_id in state.fields, state.fields.get(field_id)


def _same(stored: FieldValue, wanted: FieldValue) -> bool:
    if isinstance(stored, list) and isinstance(wanted, list):
        return set(stored) == set(wanted)
    return stored == wanted or (_is_blank(stored) and wanted is None)


def _is_blank(stored: FieldValue) -> bool:
    return stored is None or stored in ("", [])
