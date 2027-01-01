"""The types a new custom field can have."""

from enum import StrEnum


class CustomFieldType(StrEnum):
    """The names Paperless-ngx uses."""

    STRING = "string"
    LONG_TEXT = "longtext"
    URL = "url"
    DATE = "date"
    BOOLEAN = "boolean"
    INTEGER = "integer"
    FLOAT = "float"
    MONETARY = "monetary"
    DOCUMENT_LINK = "documentlink"
    SELECT = "select"
