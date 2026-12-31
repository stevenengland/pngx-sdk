"""Checks for single settings.

Each function raises ``ValueError`` with the rest of a sentence that starts
with the name of the source. The text never quotes the value.
"""

import re


def parse_token(text: str) -> str:
    """Read an API token, without the line break a file may add."""
    token = text.strip()
    # Visible ASCII is all an HTTP header carries unchanged.
    if not re.fullmatch("[!-~]+", token):
        raise ValueError("does not look like an API token")
    return token
