"""What the value of a custom field has to be."""

from dataclasses import dataclass

from pngx_sdk._backend._custom_field import CustomField
from pngx_sdk._backend._field_comparison import FieldComparison
from pngx_sdk._backend._field_value import FieldValue


@dataclass(frozen=True, slots=True)
class FieldCondition:
    """One condition on one custom field.

    A document without a value in the field never meets it. An amount with a
    currency fits amounts in this currency only. Without one it is compared with
    amounts in every currency, as a number.

    Attributes:
        field: The field, as ``MasterDataPort.custom_fields`` returned it.
        comparison: ``CONTAINS`` fits text, long text and web addresses,
            ``AT_LEAST`` and ``AT_MOST`` fit dates, numbers and amounts.
        wanted: The value to compare with, in the form a document holds it.
    """

    field: CustomField
    comparison: FieldComparison
    wanted: FieldValue
