"""A file name that is safe on every system."""

import os
import re

from pngx_sdk._cli._output._clean_text import clean_text

_REFUSED = re.compile(r'[<>:"|?*]')
_RESERVED = re.compile(
    r"(con|prn|aux|nul|conin\$|conout\$|(com|lpt)[0-9\u00b9\u00b2\u00b3]) *(\.|$)",
    re.IGNORECASE,
)


def safe_file_name(proposed: str, otherwise: str) -> str:
    """Turn a name from the server into one that stays in its directory.

    The rules of Windows count everywhere, so a document has the same name on
    every system and on a shared drive.

    Args:
        proposed: The name from the server. It may hold a path.
        otherwise: The name when nothing of ``proposed`` is left.

    Returns:
        The last part of the path without control characters. A refused
        character becomes a hyphen. The name does not start with a dot, so the
        file is never hidden.
    """
    last_part = re.split(r"[/\\]", proposed)[-1]
    name = _REFUSED.sub("-", clean_text(last_part)).strip(". ")
    if _RESERVED.match(name):
        return f"_{name}"
    return name or otherwise


def name_with_id(name: str, document_id: int) -> str:
    """Put the id of a document into its file name, before the last extension.

    Args:
        name: A safe name, as ``safe_file_name`` returns it.
        document_id: Id of the document.

    Returns:
        A name that no other document gets, such as ``invoice (1423).pdf``.
    """
    stem, extension = os.path.splitext(name)
    return f"{stem} ({document_id}){extension}"
