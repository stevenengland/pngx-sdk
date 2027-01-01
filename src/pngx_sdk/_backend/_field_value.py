"""What a custom field of a document can hold."""

type FieldValue = str | int | float | bool | list[int] | None
"""Text, a number, a yes or no, or the ids of linked documents.

A date and an amount arrive as text. A select field holds the id of an option.
"""
