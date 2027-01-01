"""From the options of ``upload`` to the metadata of the new document."""

from collections.abc import Collection, Sequence
from dataclasses import replace

from pngx_sdk._backend._custom_field_type import CustomFieldType
from pngx_sdk._backend._new_document import LONGEST_TITLE, NewDocument
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._date_input import parse_date
from pngx_sdk._cli._master_data._catalogue import Catalogue
from pngx_sdk._cli._master_data._field_assignment import (
    FieldAssignment,
    look_up_assignments,
)
from pngx_sdk._cli._master_data._repeated_entry import refuse_repeated_entry
from pngx_sdk._cli._text_input import checked_text
from pngx_sdk._cli._upload._upload_options import UploadOptions


def document_without_names(options: UploadOptions, file_name: str) -> NewDocument:
    """Check what can be checked before any request.

    Args:
        options: What the user asked for.
        file_name: The name of the file.

    Returns:
        The document with the values that need no lookup.

    Raises:
        CliFailure: When a value is wrong.
    """
    title, created = options.title, options.created
    _refuse_undecodable("The name of the file", file_name)
    _refuse_undecodable("--title", title or "")
    for given in options.set_fields or ():
        _refuse_undecodable("--set-field", given)
    return NewDocument(
        file_name=file_name,
        title=None if title is None else checked_text(title, "--title", LONGEST_TITLE),
        created=None if created is None else parse_date(created, "--created"),
    )


async def look_up_document(
    options: UploadOptions, known: NewDocument, catalogue: Catalogue
) -> NewDocument:
    """Find the entries behind the names.

    Args:
        options: What the user asked for.
        known: What ``document_without_names`` returned.
        catalogue: Asked only for the kinds that occur.

    Returns:
        The document as it can be sent.

    Raises:
        CliFailure: When a name or a value is wrong.
    """
    senders = await catalogue.correspondents.by_name(_given(options.correspondent))
    kinds = await catalogue.document_types.by_name(_given(options.document_type))
    tags = await catalogue.tags.by_name(options.tags or ())
    assigned = await look_up_assignments(
        options.set_fields or (), catalogue.custom_fields
    )
    refuse_repeated_entry("custom field", [each.field for each in assigned])
    _refuse_links(assigned)
    return replace(
        known,
        correspondent=next((sender.id for sender in senders), None),
        document_type=next((kind.id for kind in kinds), None),
        tags=[tag.id for tag in tags],
        fields={each.field.id: each.stored for each in assigned},
    )


def _refuse_undecodable(what: str, given: str) -> None:
    # Bytes of an argument that are no UTF-8 arrive as characters that cannot be
    # sent, and the run would fail only once it is sending.
    try:
        given.encode("utf-8")
    except UnicodeEncodeError:
        raise CliFailure(
            CliErrorCode.INVALID_VALUE, f"{what} is not valid UTF-8 text."
        ) from None


def _refuse_links(assigned: Sequence[FieldAssignment]) -> None:
    links = [
        each.field.name
        for each in assigned
        if each.field.data_type == CustomFieldType.DOCUMENT_LINK
        and each.stored is not None
    ]
    if links:
        raise CliFailure(
            CliErrorCode.INVALID_VALUE,
            f"The field {links[0]!r} links to documents. With an upload, "
            "Paperless-ngx would not add the link back. Upload the file first and "
            "set the link with edit --set-field.",
        )


def _given(name: str | None) -> Collection[str]:
    return () if name is None else (name,)
