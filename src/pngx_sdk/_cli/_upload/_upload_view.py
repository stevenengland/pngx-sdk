"""The metadata of an uploaded document as the output shows it."""

from collections.abc import Sequence

from pngx_sdk._backend._document_state import DocumentState
from pngx_sdk._backend._entry_kind import EntryKind
from pngx_sdk._backend._new_document import NewDocument
from pngx_sdk._cli._changes._changed_item import ChangedItem
from pngx_sdk._cli._changes._custom_field_change import custom_field_change
from pngx_sdk._cli._changes._document_names import References, read_names
from pngx_sdk._cli._changes._field_change import FieldChange
from pngx_sdk._cli._master_data._catalogue import Catalogue


def uploaded_item(file_name: str, metadata: Sequence[FieldChange] = ()) -> ChangedItem:
    """Describe a document that does not exist yet.

    Args:
        file_name: The name of its file.
        metadata: What was asked for, as far as it is known.

    Returns:
        The planned document, without a task.
    """
    named = FieldChange("file", None, file_name)
    return ChangedItem(None, {"file": file_name, "task": None}, [named, *metadata])


async def metadata_changes(
    document: NewDocument | DocumentState, catalogue: Catalogue
) -> Sequence[FieldChange]:
    """List every value the document has.

    Args:
        document: What was asked for, or what the server stored.
        catalogue: Leads to the names.

    Returns:
        One change for each value. There is nothing before it.
    """
    names = await read_names(catalogue, [_references(document)])
    definitions = await catalogue.custom_fields.by_id(document.fields)
    once = names.properties(document).items()
    changes = [FieldChange(name, None, after) for name, after in once if after]
    if document.tags:
        changes.append(FieldChange("tags", [], names.tags(document.tags)))
    return [
        *changes,
        *(
            custom_field_change(definition, {}, document.fields)
            for definition in definitions.values()
        ),
    ]


def _references(document: NewDocument | DocumentState) -> References:
    sender, kind = document.correspondent, document.document_type
    return {
        EntryKind.TAGS: frozenset(document.tags),
        EntryKind.CORRESPONDENTS: frozenset(filter(None, (sender,))),
        EntryKind.DOCUMENT_TYPES: frozenset(filter(None, (kind,))),
    }
