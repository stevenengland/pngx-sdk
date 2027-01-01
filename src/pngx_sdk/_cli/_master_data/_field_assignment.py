"""``--set-field NAME=VALUE``, from the text to a field and its value."""

from collections.abc import Sequence
from dataclasses import dataclass

from pngx_sdk._backend._amount_currency import currency_of
from pngx_sdk._backend._custom_field import CustomField
from pngx_sdk._backend._custom_field_type import CustomFieldType
from pngx_sdk._backend._field_value import FieldValue
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._master_data._entry_lookup import EntryLookup
from pngx_sdk._cli._master_data._field_input import parse_field_value


@dataclass(frozen=True, slots=True)
class FieldAssignment:
    """A custom field and the value it gets, ``None`` for no value."""

    field: CustomField
    stored: FieldValue


async def look_up_assignments(
    given: Sequence[str], custom_fields: EntryLookup[CustomField]
) -> Sequence[FieldAssignment]:
    """Find the fields behind the names and read the values.

    The first ``=`` ends the name, so a value may hold more of them. A field with
    a ``=`` in its name is written as ``id:5=VALUE``.

    Args:
        given: What the user wrote, one text for each ``--set-field``.
        custom_fields: The way from a name to its field.

    Returns:
        One assignment for each text.

    Raises:
        CliFailure: When a name or a value is wrong.
    """
    pairs = list(map(_name_and_text, given))
    fields = await custom_fields.each_by_name([name for name, _ in pairs])
    texts = [text for _, text in pairs]
    return list(map(_assignment, fields, texts))


def _name_and_text(given: str) -> tuple[str, str]:
    name, sign, text = given.partition("=")
    if not sign or not name.strip():
        raise CliFailure(
            CliErrorCode.USAGE, f"--set-field needs NAME=VALUE, not {given!r}."
        )
    return name.strip(), text


def _assignment(field: CustomField, text: str) -> FieldAssignment:
    stored = parse_field_value(field, text)
    is_amount = stored is not None and field.data_type == CustomFieldType.MONETARY
    if is_amount and not currency_of(str(stored)):
        raise CliFailure(
            CliErrorCode.INVALID_VALUE,
            f"The field {field.name!r} needs a currency, such as EUR{stored}.",
        )
    return FieldAssignment(field, stored)
