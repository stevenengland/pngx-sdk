"""The value of ``--pages``."""

import re
from dataclasses import dataclass
from typing import Self

import typer

# Python refuses to read a number with thousands of digits.
_RANGE = re.compile("([0-9]{1,18})(?:-([0-9]{1,18}))?")


@dataclass(frozen=True, slots=True)
class PageRange:
    """Pages a user asked for. Nobody has checked that the file has them.

    Attributes:
        first: The first page, counted from 1.
        last: The last page, or ``None`` for the last one of the file.
    """

    first: int = 1
    last: int | None = None

    @classmethod
    def parse(cls, given: str) -> Self:
        """Read one page such as ``3`` or a range such as ``3-5``.

        Args:
            given: What the user wrote.

        Returns:
            The range.

        Raises:
            BadParameter: When the text has another form.
        """
        found = _RANGE.fullmatch(given)
        if found is None:
            raise typer.BadParameter(
                f"{given!r} is neither a page such as 3 nor a range such as 3-5."
            )
        first, last = found.groups()
        return cls(int(first), int(last or first))
