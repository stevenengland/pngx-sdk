"""The value of a custom field as the server sends it."""

from dataclasses import dataclass
from typing import Annotated

from pydantic import Field

from pngx_sdk._backend._field_value import FieldValue


@dataclass(frozen=True, slots=True)
class FieldAnswer:
    """The id of a custom field and what one document holds in it."""

    field_id: Annotated[int, Field(validation_alias="field")]
    stored: Annotated[FieldValue, Field(validation_alias="value")]
