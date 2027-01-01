"""Why a custom field shows nothing."""

from enum import Enum


class FieldGap(Enum):
    """The two ways a document can lack a value. A table shows the text.

    JSON follows ``show``: a field without a value is ``null``, and a field that
    is not on the document has no key.
    """

    NOT_ASSIGNED = "(not assigned)"
    WITHOUT_VALUE = "(empty)"
