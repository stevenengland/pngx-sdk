"""Whether a part of a page is still as its writer stored it.

The library repairs a damaged stream as far as it can and says nothing, so a
part of the text can be gone. The checksum of the stream shows it.
"""

import zlib

from pypdf.generic import StreamObject

from pngx_sdk._pdf._page_parts import resolved

_FLATE = ("/FlateDecode", "/Fl")
_HEADER_SIZE = 2
# One byte unpacks to about a thousand at most, so a step stays below 5 MB.
_STEP = 4096


def is_stored_whole(stream: StreamObject) -> bool:
    """Compare a compressed stream with its checksum.

    Damage from before the compression is not found, nor damage in a stream
    that is stored in another way.

    Args:
        stream: The stream to check, with one filter at most.

    Returns:
        ``False`` when it is cut off or has other bytes than its writer put
        there.
    """
    filters = map(str, resolved(stream.get("/Filter")))
    # The base class returns the stored bytes. The subclass unpacks them.
    return next(filters, None) not in _FLATE or _is_whole(StreamObject.get_data(stream))


def _is_whole(packed: bytes) -> bool:
    """Whether zlib gets through a stream and finds its header and checksum right.

    Some writers leave the checksum out. Nothing of the text is missing then,
    so a stream that only ends too early gets a second try without both.
    """
    try:
        return (
            not packed
            or _reaches_its_end(packed, zlib.MAX_WBITS)
            or _reaches_its_end(packed[_HEADER_SIZE:], -zlib.MAX_WBITS)
        )
    except zlib.error:
        return False


def _reaches_its_end(packed: bytes, window_bits: int) -> bool:
    """Unpack a stream in steps and keep nothing of it.

    Args:
        packed: The stream.
        window_bits: What zlib expects. A negative number stands for a stream
            without header and checksum.
    """
    inflater = zlib.decompressobj(window_bits)
    for place in range(0, len(packed), _STEP):
        inflater.decompress(packed[place : place + _STEP])
        if inflater.eof:
            break
    return inflater.eof
