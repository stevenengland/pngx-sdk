"""Checks for single settings.

Each function raises ``ValueError`` with the rest of a sentence that starts
with the name of the source. The text never quotes the value.
"""

import math
import re


def parse_page_size(text: str) -> int:
    """Read the number of entries on a page."""
    if not text.isdecimal() or int(text) < 1:
        raise ValueError("must be a whole number above 0")
    return int(text)


def parse_sparse_text_limit(text: str) -> int:
    """Read the characters per page that are enough. 0 is a value."""
    if not text.isdecimal():
        raise ValueError("must be a whole number, 0 or above")
    return int(text)


def parse_timeout(text: str) -> float:
    """Read a time limit in seconds."""
    try:
        seconds = float(text)
    except ValueError:
        seconds = math.nan
    if not 0 < seconds < math.inf:
        raise ValueError("must be a number of seconds above 0")
    return seconds


def parse_switch(text: str) -> bool:
    """Read a yes or no. TOML gives ``True``, so the case does not count."""
    switch = {"true": True, "false": False}.get(text.lower())
    if switch is None:
        raise ValueError("must be true or false")
    return switch


def parse_token(text: str) -> str:
    """Read an API token, without the line break a file may add."""
    token = text.strip()
    # Visible ASCII is all an HTTP header carries unchanged.
    if not re.fullmatch("[!-~]+", token):
        raise ValueError("does not look like an API token")
    return token
