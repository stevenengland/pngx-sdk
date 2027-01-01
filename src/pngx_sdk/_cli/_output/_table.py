"""Plain aligned text, the readable form of the data."""

from collections.abc import Sequence

from pngx_sdk._cli._output._clean_text import clean_text


def format_table(headers: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    """Align ``rows`` under ``headers``.

    Args:
        headers: One title per column.
        rows: The cells of each line, as many as there are headers.

    Returns:
        The lines of the table, without trailing spaces. No cell can break
        its line or steer the terminal.
    """
    lines = [list(map(clean_text, line)) for line in (headers, *rows)]
    columns = zip(*lines, strict=True)
    widths = [max(map(len, column)) for column in columns]
    return "\n".join(_aligned(line, widths) for line in lines)


def _aligned(line: Sequence[str], widths: Sequence[int]) -> str:
    return "  ".join(map(str.ljust, line, widths)).rstrip()
