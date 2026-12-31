"""``--where``, from the text to a condition on a custom field."""

import re
from collections.abc import Sequence
from types import MappingProxyType

from pngx_sdk._backend._custom_field import CustomField
from pngx_sdk._backend._custom_field_type import CustomFieldType
from pngx_sdk._backend._field_comparison import FieldComparison
from pngx_sdk._backend._field_condition import FieldCondition
from pngx_sdk._backend._field_value import FieldValue
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._master_data._entry_lookup import EntryLookup
from pngx_sdk._cli._master_data._field_input import parse_field_value

_CONDITION = re.compile("(.+?)(>=|<=|=|~)(.*)", re.DOTALL)
_TEXTS = (CustomFieldType.STRING, CustomFieldType.LONG_TEXT, CustomFieldType.URL)
_ORDERED = (
    CustomFieldType.DATE,
    CustomFieldType.INTEGER,
    CustomFieldType.FLOAT,
    CustomFieldType.MONETARY,
)
_FURTHER_SIGNS = MappingProxyType(
    {
        FieldComparison.CONTAINS: _TEXTS,
        FieldComparison.AT_LEAST: _ORDERED,
        FieldComparison.AT_MOST: _ORDERED,
    }
)


async def look_up_conditions(
    given: Sequence[str], custom_fields: EntryLookup[CustomField]
) -> Sequence[FieldCondition]:
    """Find the fields behind the names and read the values.

    The first sign ends the name, as in ``--set-field``. A field with a sign in
    its name is written as ``id:5>=VALUE``.

    Args:
        given: What the user wrote, one text for each ``--where``.
        custom_fields: The way from a name to its field.

    Returns:
        One condition for each text.

    Raises:
        CliFailure: When a name, a sign or a value is wrong.
    """
    parts = list(map(_parts_of, given))
    fields = [
        field for name, _, _ in parts for field in await custom_fields.by_name([name])
    ]
    return [
        _condition(field, sign, wanted)
        for field, (_, sign, wanted) in zip(fields, parts, strict=True)
    ]


def _parts_of(given: str) -> tuple[str, FieldComparison, str]:
    found = _CONDITION.fullmatch(given.strip())
    if found is None:
        raise CliFailure(
            CliErrorCode.USAGE,
            f"--where {given!r} needs a name, one of the signs = ~ >= <= and a "
            "value. Put it in quotes, because a shell takes > and < for itself.",
        )
    name, sign, wanted = found.groups()
    return name.strip(), FieldComparison(sign), wanted.strip()


def _condition(
    field: CustomField, sign: FieldComparison, wanted: str
) -> FieldCondition:
    if field.data_type not in _FURTHER_SIGNS.get(sign, (field.data_type,)):
        fitting = [FieldComparison.EQUAL] + [
            each for each, types in _FURTHER_SIGNS.items() if field.data_type in types
        ]
        raise _refusal(
            f"{sign} does not fit the field {field.name!r} of the type "
            f"{field.data_type}. It takes {' '.join(fitting)}."
        )
    if not wanted:
        raise _refusal(
            f"There is no value after {sign}. "
            "--empty finds the documents without a value in a field."
        )
    return FieldCondition(field, sign, _value_of(field, sign, wanted))


def _value_of(field: CustomField, sign: FieldComparison, wanted: str) -> FieldValue:
    if sign is FieldComparison.CONTAINS:
        return wanted
    return parse_field_value(field, wanted)


def _refusal(message: str) -> CliFailure:
    return CliFailure(CliErrorCode.INVALID_VALUE, message)
