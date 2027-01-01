"""Text without the characters that steer a terminal or hide from a reader.

Titles, names and snippets come from scanned letters and from other users. An
escape sequence in them could rewrite the screen, and a bidi override or an
invisible character could make a reader see something else than is there.
"""

import json
import unicodedata

_CONTROL = frozenset(("Cc", "Cf", "Zl", "Zp"))


def clean_text(text: str) -> str:
    """Return ``text`` on one line, with a space for each line break or tab."""
    return "".join(map(_without_control, text))


def clean_lines(text: str) -> str:
    """Return ``text`` with its line breaks and tabs, and otherwise clean.

    Every kind of line break becomes a plain one. A lone carriage return would
    let the end of a line cover its beginning.
    """
    lines = [line.split("\t") for line in text.splitlines()]
    return "\n".join("\t".join(map(clean_text, parts)) for parts in lines)


def escape_control(json_text: str) -> str:
    """Write the control characters in JSON text as escapes.

    ``json.dumps`` escapes only some of them. The object stays the same.

    Args:
        json_text: Finished JSON. Line breaks in it are its layout.

    Returns:
        JSON that no terminal takes for a command.
    """
    return "".join(map(_escaped_control, json_text))


def _without_control(character: str) -> str:
    if unicodedata.category(character) not in _CONTROL:
        return character
    return " " if character.isspace() else ""


def _escaped_control(character: str) -> str:
    if character == "\n" or unicodedata.category(character) not in _CONTROL:
        return character
    return json.dumps(character).strip('"')
