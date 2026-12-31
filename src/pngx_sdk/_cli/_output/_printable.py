"""Text that stdout can show, whatever its encoding is.

A console on Windows, or a pipe in a bare environment, may not know every
character. Writing one it does not know would end the run with a crash.
"""

import json
import sys
from collections.abc import Mapping


def printable_json(envelope: Mapping[str, object]) -> str:
    """Write JSON with real characters, or with escapes where stdout lacks one.

    Args:
        envelope: The object to write.

    Returns:
        The JSON text. Both forms parse to the same object.
    """
    text = json.dumps(envelope, indent=2, ensure_ascii=False)
    if printable_text(text) == text:
        return text
    return json.dumps(envelope, indent=2)


def printable_text(text: str) -> str:
    """Replace each character stdout cannot show by its escape."""
    encoding = sys.stdout.encoding
    return text.encode(encoding, errors="backslashreplace").decode(encoding)
