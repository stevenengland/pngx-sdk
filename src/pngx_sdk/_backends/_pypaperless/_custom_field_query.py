"""Conditions on custom fields, in the query language of the server."""

import json
from types import MappingProxyType

from pngx_sdk._backend._amount_currency import currency_of
from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._custom_field import CustomField
from pngx_sdk._backend._custom_field_type import CustomFieldType
from pngx_sdk._backend._document_filters import DocumentFilters
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backend._field_comparison import FieldComparison
from pngx_sdk._backend._field_condition import FieldCondition

type _Expression = list[object]

# The server refuses more, with an answer that names no reason a user knows.
_MOST_COMPARISONS = 20
_EQUALS = "exact"
_CONTAINS = "icontains"
_OPERATORS = MappingProxyType(
    {
        FieldComparison.EQUAL: _EQUALS,
        FieldComparison.CONTAINS: _CONTAINS,
        FieldComparison.AT_LEAST: "gte",
        FieldComparison.AT_MOST: "lte",
    }
)


def custom_field_query(filters: DocumentFilters) -> str:
    """Write the conditions on custom fields the way the server reads them.

    Args:
        filters: All conditions of a search.

    Returns:
        The query, or an empty text without such a condition.

    Raises:
        BackendError: When there are more than the server allows.
    """
    conditions = [
        *map(_compared, filters.field_conditions),
        *map(_empty, filters.empty_fields),
    ]
    if not conditions:
        return ""
    needed = _comparisons_in(conditions)
    if needed > _MOST_COMPARISONS:
        raise BackendError(
            ErrorKind.INVALID_REQUEST,
            f"The conditions on custom fields need {needed} comparisons, and "
            f"Paperless-ngx allows {_MOST_COMPARISONS}. Some conditions need several.",
        )
    return json.dumps(_all_of(*conditions))


def _comparisons_in(part: object) -> int:
    if not isinstance(part, list):
        return 0
    # Only a comparison starts with the id of a field.
    if isinstance(part[0], int):
        return 1
    return sum(map(_comparisons_in, part))


def _compared(condition: FieldCondition) -> _Expression:
    field, wanted = condition.field, condition.wanted
    compared: _Expression = [field.id, _OPERATORS[condition.comparison], wanted]
    if field.data_type != CustomFieldType.MONETARY or not isinstance(wanted, str):
        return compared
    # The server compares the numbers and drops the currency.
    currency = currency_of(wanted)
    if currency:
        return _all_of(compared, [field.id, "istartswith", currency])
    return _all_of(compared, _not(_blank_amount(field)))


def _empty(field: CustomField) -> _Expression:
    without = _not([field.id, "isnull", False])
    match field.data_type:
        case CustomFieldType.URL:
            # The server compares no address with an empty text. Each address it
            # stores has a scheme, and with it a colon.
            return _not([field.id, _CONTAINS, ":"])
        case CustomFieldType.STRING | CustomFieldType.LONG_TEXT:
            return _one_of(without, [field.id, _EQUALS, ""])
        case CustomFieldType.DOCUMENT_LINK:
            return _one_of(without, [field.id, _EQUALS, []])
        case CustomFieldType.MONETARY:
            return _one_of(without, _blank_amount(field))
        case _:
            return without


def _blank_amount(field: CustomField) -> _Expression:
    # The server takes an empty text for 0. A real 0 holds the digit, and an
    # amount such as -5, which the server takes for 0 as well, holds the sign.
    return _all_of(
        [field.id, _EQUALS, "0"],
        _not([field.id, _CONTAINS, "0"]),
        _not([field.id, _CONTAINS, "-"]),
    )


def _all_of(*parts: _Expression) -> _Expression:
    return ["AND", list(parts)]


def _one_of(*parts: _Expression) -> _Expression:
    return ["OR", list(parts)]


def _not(part: _Expression) -> _Expression:
    return ["NOT", part]
