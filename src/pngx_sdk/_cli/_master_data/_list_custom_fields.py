"""``custom-fields list``: all custom fields with their types and options."""

from pngx_sdk._backend._custom_field import CustomField
from pngx_sdk._cli._master_data._listing import Listing
from pngx_sdk._cli._master_data._noun import Noun


def _as_json(field: CustomField) -> dict[str, object]:
    return {
        "id": field.id,
        "name": field.name,
        "type": field.data_type,
        "options": list(field.options.values()),
    }


def _row(field: CustomField) -> tuple[str, ...]:
    labels = ", ".join(field.options.values())
    return str(field.id), field.name, field.data_type, labels


CUSTOM_FIELD_LIST = Listing[CustomField](
    noun=Noun("custom fields"),
    read=lambda master_data: master_data.custom_fields(),
    headers=("ID", "Name", "Type", "Options"),
    row=_row,
    as_json=_as_json,
)
