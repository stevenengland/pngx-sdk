"""Reading the form that an upload sends."""

import re
from dataclasses import dataclass

_LINE = b"\r\n"


@dataclass(frozen=True)
class SentForm:
    """The values by their key, in the order they came, and the file."""

    values: dict[str, list[str]]
    file_name: str
    raw: bytes


def read_form(sent: bytes) -> SentForm:
    """Take the body of a request apart. It fails when the body is cut off."""
    delimiter = sent.split(_LINE, 1)[0]
    assert delimiter.startswith(b"--")
    first, *parts, end = sent.split(delimiter)
    assert (first, end) == (b"", b"--\r\n")
    values: dict[str, list[str]] = {}
    file_name, raw = "", b""
    for part in parts:
        head, body = part.removesuffix(_LINE).split(_LINE * 2, 1)
        named = dict(re.findall(r'(name|filename)="([^"]*)"', head.decode("utf-8")))
        if named["name"] == "document":
            file_name, raw = named.get("filename", ""), body
        else:
            values.setdefault(named["name"], []).append(body.decode("utf-8"))
    return SentForm(values, file_name, raw)
