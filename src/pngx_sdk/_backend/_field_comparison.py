"""How a search compares the value of a custom field."""

from enum import StrEnum


class FieldComparison(StrEnum):
    """The comparisons, each written as its sign."""

    EQUAL = "="
    CONTAINS = "~"
    AT_LEAST = ">="
    AT_MOST = "<="
