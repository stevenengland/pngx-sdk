"""From the options of ``edit`` to the steps of the change."""

from collections.abc import Collection, Sequence

from pngx_sdk._backend._document_properties import DocumentProperties
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._date_input import parse_date
from pngx_sdk._cli._edit._change_step import ChangeStep
from pngx_sdk._cli._edit._edit_options import EditOptions
from pngx_sdk._cli._edit._field_step import FieldStep
from pngx_sdk._cli._edit._property_step import PropertyStep
from pngx_sdk._cli._edit._tag_step import TagStep
from pngx_sdk._cli._master_data._catalogue import Catalogue
from pngx_sdk._cli._master_data._field_assignment import look_up_assignments
from pngx_sdk._cli._master_data._repeated_entry import refuse_repeated_entry
from pngx_sdk._cli._master_data._tag_tree import TagTree
from pngx_sdk._cli._single_value import refuse_repeated_options, single_value
from pngx_sdk._cli._text_input import checked_text, refuse_undecodable


def properties_without_names(options: EditOptions) -> DocumentProperties:
    """Check what can be checked before any request.

    Args:
        options: What the user asked for.

    Returns:
        The properties that need no lookup.

    Raises:
        CliFailure: When a value is wrong, options contradict each other or
            there is nothing to change.
    """
    refuse_repeated_options(
        {
            "--title": options.title,
            "--created": options.created,
            "--correspondent": options.correspondent,
            "--document-type": options.document_type,
            "--wait": options.wait,
        }
    )
    _refuse_contradiction(options)
    properties = DocumentProperties()
    title, created = single_value(options.title), single_value(options.created)
    if title is not None:
        properties["title"] = checked_text(title, "--title")
    if created is not None:
        properties["created"] = parse_date(created, "--created")
    if options.clear_correspondent:
        properties["correspondent"] = None
    if options.clear_document_type:
        properties["document_type"] = None
    refuse_undecodable("--set-field", *(options.set_fields or ()))
    return properties


async def look_up_steps(
    options: EditOptions, properties: DocumentProperties, catalogue: Catalogue
) -> Sequence[ChangeStep]:
    """Find the entries behind the names.

    Args:
        options: What the user asked for.
        properties: What ``properties_without_names`` returned.
        catalogue: Asked only for the kinds that occur.

    Returns:
        The steps in the order they are sent. The bulk calls come first, because
        the server checks them before it changes anything.

    Raises:
        CliFailure: When a name or a value is wrong, or named twice.
    """
    named = DocumentProperties(**properties)
    sender_name = single_value(options.correspondent)
    for sender in await catalogue.correspondents.by_name(_given(sender_name)):
        named["correspondent"] = sender.id
    kind_name = single_value(options.document_type)
    for kind in await catalogue.document_types.by_name(_given(kind_name)):
        named["document_type"] = kind.id
    steps: list[ChangeStep] = []
    if options.add_tags or options.remove_tags:
        steps.append(await _tag_step(options, catalogue))
    if options.set_fields or options.remove_fields:
        steps.append(await _field_step(options, catalogue))
    if named:
        steps.append(PropertyStep(named))
    return steps


def _refuse_contradiction(options: EditOptions) -> None:
    if options.correspondent is not None and options.clear_correspondent:
        raise _usage("--correspondent and --clear-correspondent exclude each other.")
    if options.document_type is not None and options.clear_document_type:
        raise _usage("--document-type and --clear-document-type exclude each other.")
    asked = (
        options.title,
        options.created,
        options.correspondent,
        options.document_type,
        options.clear_correspondent or None,
        options.clear_document_type or None,
        options.add_tags,
        options.remove_tags,
        options.set_fields,
        options.remove_fields,
    )
    if all(each is None for each in asked):
        raise _usage("Nothing to change. Name at least one new value.")


async def _tag_step(options: EditOptions, catalogue: Catalogue) -> TagStep:
    add = await catalogue.tags.by_name(options.add_tags or ())
    remove = await catalogue.tags.by_name(options.remove_tags or ())
    refuse_repeated_entry("tag", (*add, *remove))
    return TagStep(
        add=frozenset(tag.id for tag in add),
        remove=frozenset(tag.id for tag in remove),
        tree=TagTree(await catalogue.tags.all_entries()),
    )


async def _field_step(options: EditOptions, catalogue: Catalogue) -> FieldStep:
    assigned = await look_up_assignments(
        options.set_fields or (), catalogue.custom_fields
    )
    removed = await catalogue.custom_fields.by_name(options.remove_fields or ())
    fields = [*(each.field for each in assigned), *removed]
    refuse_repeated_entry("custom field", fields)
    return FieldStep(
        definitions={field.id: field for field in fields},
        assign={each.field.id: each.stored for each in assigned},
    )


def _given(name: str | None) -> Collection[str]:
    return () if name is None else (name,)


def _usage(message: str) -> CliFailure:
    return CliFailure(CliErrorCode.USAGE, message)
