"""What was read from a private file."""

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class PrivateText:
    """The text of one opened file, and the access rights it had.

    Attributes:
        text: The content. It can hold the token, so it is kept out of ``repr``.
        is_shared: Whether other users have any right to the file.
    """

    text: str = field(repr=False)
    is_shared: bool
