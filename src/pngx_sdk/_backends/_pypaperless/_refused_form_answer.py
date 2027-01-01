"""The refusal of an upload form that holds no file."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RefusedFormAnswer:
    """The server words the reasons in the language of the request.

    Attributes:
        document: Why it takes no file from the form.
    """

    document: list[str]
