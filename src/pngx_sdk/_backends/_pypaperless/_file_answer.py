"""A file as the server sends it."""

import re
from urllib.parse import unquote

import httpx

from pngx_sdk._backend._document_file import DocumentFile
from pngx_sdk._backends._pypaperless._error_translation import translate_error

# The plain "filename" next to it has lost its umlauts.
_NAME = re.compile(r"filename\*=utf-8''([^;]+)", re.IGNORECASE)


def read_file(response: httpx.Response) -> DocumentFile:
    """Check an answer that should be a file.

    Args:
        response: What the server sent.

    Returns:
        The file.

    Raises:
        BackendError: When the server refused the request or sent something
            else, such as the login page of a proxy.
    """
    try:
        return _file_in(response.raise_for_status())
    except Exception as error:
        raise translate_error(error) from None


def _file_in(response: httpx.Response) -> DocumentFile:
    named = _NAME.search(response.headers.get("Content-Disposition", ""))
    if named is None:
        raise ValueError("no file name")
    return DocumentFile(unquote(named.group(1)), response.content)
