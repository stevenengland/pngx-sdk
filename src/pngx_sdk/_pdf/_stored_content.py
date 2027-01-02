"""Whether a part of a page is still as its writer stored it.

The library repairs a damaged stream as far as it can and says nothing, so a
part of the text can be gone. The checksum of the stream shows it.
"""

import zlib

from pypdf.generic import StreamObject

from pngx_sdk._pdf._page_parts import resolved

_FLATE = ("/FlateDecode", "/Fl")
_HEADER_SIZE = 2
# The zlib header names deflate in its first four bits, and its two bytes read
# as one number are a multiple of 31.
_METHOD_BITS = 15
_DEFLATE = 8
_DIVISOR = 31
_CHECKSUM_SIZE = 4
# One byte unpacks to about a thousand at most, so a step stays below 5 MB.
_STEP = 4096


def is_stored_whole(stream: StreamObject) -> bool:
    """Compare a compressed stream with its checksum.

    Damage from before the compression is not found, nor damage in a stream
    that is stored in another way.

    Args:
        stream: The stream to check.

    Returns:
        ``False`` when it is cut off or has other bytes than its writer put
        there.
    """
    filters = map(str, resolved(stream.get("/Filter")))
    # The base class returns the stored bytes. The subclass unpacks them.
    return next(filters, None) not in _FLATE or _is_whole(StreamObject.get_data(stream))


def _is_header(header: bytes) -> bool:
    """Whether the two bytes before the deflate data say what it is."""
    is_deflate = header[0] & _METHOD_BITS == _DEFLATE
    return is_deflate and not int.from_bytes(header) % _DIVISOR


def _is_whole(packed: bytes) -> bool:
    """Unpack a stream in steps and keep nothing but its checksum."""
    inflater = zlib.decompressobj(-zlib.MAX_WBITS)
    checksum = zlib.adler32(b"")
    place = _HEADER_SIZE
    while place < len(packed) and not inflater.eof:
        step = packed[place : place + _STEP]
        try:
            unpacked = inflater.decompress(step)
        except zlib.error:
            return False
        checksum = zlib.adler32(unpacked, checksum)
        place += len(step)
    if packed and not _is_header(packed[:_HEADER_SIZE]):
        return False
    end = place - len(inflater.unused_data)
    stored = packed[end : end + _CHECKSUM_SIZE]
    # Some writers leave the checksum out. Nothing of the text is missing then.
    is_checked = len(stored) < _CHECKSUM_SIZE or int.from_bytes(stored) == checksum
    return not packed or (inflater.eof and is_checked)
