"""Setting and removing custom fields."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from pngx_sdk._backend._custom_field import CustomField
from pngx_sdk._backend._document_state import DocumentState
from pngx_sdk._backend._documents_port import DocumentsPort
from pngx_sdk._backend._field_value import FieldValue
from pngx_sdk._cli._changes._field_change import ChangedValue, FieldChange
from pngx_sdk._cli._changes._field_gap import FieldGap
from pngx_sdk._cli._edit._document_names import DocumentNames, References
from pngx_sdk._cli._master_data._label import label_of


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
        """One request takes all documents."""
        return True

    @property
    def linked_documents(self) -> frozenset[int]:
        """The documents that the new values link to."""
        lists = [stored for stored in self.assign.values() if isinstance(stored, list)]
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

    def changes(
        self, before: DocumentState, after: DocumentState, names: DocumentNames
    ) -> list[FieldChange]:
        """List the fields that differ.

        A field can be called "title", so its name stands behind ``fields.``.
        """
        shown = [
            FieldChange(
                f"fields.{label_of(field)}",
                _shown(field, before.fields),
                _shown(field, after.fields),
            )
            for field in self.definitions.values()
        ]
        return [each for each in shown if each.before != each.after]

    def references(self, state: DocumentState) -> References:
        """Return nothing, because the step knows its fields."""
        return {}

    async def send(self, documents: DocumentsPort, ids: Sequence[int]) -> None:
        """Send one request for all documents."""
        remove = [each for each in self.definitions if each not in self.assign]
        await documents.modify_fields(ids, assign=self.assign, remove=remove)


def _same(stored: FieldValue, wanted: FieldValue) -> bool:
    if isinstance(stored, list) and isinstance(wanted, list):
        return set(stored) == set(wanted)
    return stored == wanted or (_is_blank(stored) and wanted is None)


def _is_blank(stored: FieldValue) -> bool:
    return stored is None or stored in ("", [])


def _shown(field: CustomField, stored: Mapping[int, FieldValue]) -> ChangedValue:
    if field.id not in stored:
        return FieldGap.NOT_ASSIGNED
    present = field.shown(stored[field.id])
    return FieldGap.WITHOUT_VALUE if present is None else present
