"""From what a user wrote to the value of a custom field."""

import math
import re
from collections.abc import Callable
from types import MappingProxyType
from urllib.parse import urlsplit

from pngx_sdk._backend._amount_currency import currency_of
from pngx_sdk._backend._custom_field import CustomField
from pngx_sdk._backend._custom_field_type import CustomFieldType
from pngx_sdk._backend._field_value import FieldValue
from pngx_sdk._cli._cli_error_code import CliErrorCode
from pngx_sdk._cli._cli_failure import CliFailure
from pngx_sdk._cli._date_input import parse_date
from pngx_sdk._cli._master_data._option_lookup import find_option
from pngx_sdk._cli._text_input import checked_text

# Python refuses to read a number of thousands of digits, so both limit them.
_INTEGER = re.compile("[+-]?[0-9]{1,10}")
_NUMBER = re.compile(r"[+-]?[0-9]+(\.[0-9]+)?")
_AMOUNT = re.compile(r"(-?)([0-9]{1,10})(?:\.([0-9]{1,2}))?")
_DOCUMENT_IDS = re.compile("[0-9]{1,10}( *, *[0-9]{1,10})*")
_SMALLEST_INTEGER, _LARGEST_INTEGER = -2_147_483_648, 2_147_483_647
_LONGEST_LINK = 200
_YES_OR_NO = MappingProxyType({"true": True, "yes": True, "false": False, "no": False})


def parse_field_value(field: CustomField, given: str) -> FieldValue:
    """Read a value for a custom field.

    The result is what the server stores, so it can be compared with the value
    of a document. No server is asked. Whether a linked document exists is up to
    the caller.

    Args:
        field: The definition of the field.
        given: What the user wrote. Spaces around it are dropped.

    Returns:
        The value, or ``None`` for an empty text.

    Raises:
        CliFailure: When the text is no value of this kind of field.
    """
    text = given.strip()
    if field.data_type not in _PARSERS:
        raise _refusal(
            field, f"has the type {field.data_type!r}, which pngx does not know"
        )
    return _PARSERS[field.data_type](field, text) if text else None


def _refusal(field: CustomField, reason: str) -> CliFailure:
    return CliFailure(CliErrorCode.INVALID_VALUE, f"The field {field.name!r} {reason}.")


def _short_text(field: CustomField, text: str) -> str:
    return checked_text(text, f"The value of {field.name!r}")


def _long_text(field: CustomField, text: str) -> str:
    return text


def _link(field: CustomField, text: str) -> str:
    try:
        parts = urlsplit(text)
    except ValueError:
        parts = urlsplit("")
    if not parts.scheme or not (parts.netloc or parts.path):
        raise _refusal(field, "takes a full link, such as https://example.com/page")
    if len(text) > _LONGEST_LINK:
        raise _refusal(field, f"takes a link of at most {_LONGEST_LINK} characters")
    return text


def _date(field: CustomField, text: str) -> str:
    return parse_date(text, f"The value of {field.name!r}").isoformat()


def _boolean(field: CustomField, text: str) -> bool:
    if text.lower() not in _YES_OR_NO:
        raise _refusal(field, "takes true or false")
    return _YES_OR_NO[text.lower()]


def _integer(field: CustomField, text: str) -> int:
    number = int(text) if _INTEGER.fullmatch(text) else None
    if number is None or not _SMALLEST_INTEGER <= number <= _LARGEST_INTEGER:
        raise _refusal(
            field,
            f"takes a whole number from {_SMALLEST_INTEGER} to {_LARGEST_INTEGER}",
        )
    return number


def _number(field: CustomField, text: str) -> float:
    number = float(text) if _NUMBER.fullmatch(text) else math.inf
    if not math.isfinite(number):
        raise _refusal(field, "takes a number with a point, such as 12.5")
    return number


def _amount(field: CustomField, text: str) -> str:
    """Read an amount, with or without a currency, as the web interface writes it."""
    currency = currency_of(text)
    found = _AMOUNT.fullmatch(text.removeprefix(currency))
    if found is None:
        raise _refusal(field, "takes an amount such as EUR12.50")
    sign, whole, cents = found.groups(default="")
    return f"{currency}{sign}{whole}.{cents:0<2}"


def _option(field: CustomField, text: str) -> str:
    return find_option(field, text)


def _documents(field: CustomField, text: str) -> list[int]:
    if not _DOCUMENT_IDS.fullmatch(text):
        raise _refusal(field, "takes ids of documents, such as 12,15")
    return list(dict.fromkeys(map(int, text.split(","))))


_PARSERS = MappingProxyType[str, Callable[[CustomField, str], FieldValue]](
    {
        CustomFieldType.STRING: _short_text,
        CustomFieldType.LONG_TEXT: _long_text,
        CustomFieldType.URL: _link,
        CustomFieldType.DATE: _date,
        CustomFieldType.BOOLEAN: _boolean,
        CustomFieldType.INTEGER: _integer,
        CustomFieldType.FLOAT: _number,
        CustomFieldType.MONETARY: _amount,
        CustomFieldType.DOCUMENT_LINK: _documents,
        CustomFieldType.SELECT: _option,
    }
)
