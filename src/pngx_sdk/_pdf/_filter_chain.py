"""The filters that a stream went through, one after the other.

The library undoes all of them at once and tells nothing about the steps.
"""

from collections.abc import Iterator, Sequence
from itertools import repeat

from pypdf.generic import (
    ArrayObject,
    EncodedStreamObject,
    NameObject,
    NullObject,
    PdfObject,
    StreamObject,
)

from pngx_sdk._pdf._page_parts import resolved

_FILTER = NameObject("/Filter")
_SETTINGS = NameObject("/DecodeParms")


class FilterChain:
    """The steps in which a stream is unpacked.

    Attributes:
        is_undone: Whether the library undoes every filter. It stops early and
            says nothing when only some of them have settings.
    """

    def __init__(self, stream: StreamObject) -> None:
        """Look at the filters and unpack nothing yet.

        Args:
            stream: The stream as the file holds it.
        """
        self._stream = stream
        self._filters = tuple(filter(None, resolved(stream.get(_FILTER))))
        self._settings = _settings_of(stream, len(self._filters))
        self.is_undone = len(self._settings) >= len(self._filters)

    def steps(self) -> Iterator[StreamObject]:
        """Return a stream with a single filter for each step.

        Going on to the next step unpacks the one before, so that one has to be
        counted first. A stream with one filter or none is its own only step.
        """
        if len(self._filters) < 2:
            yield self._stream
            return
        packed = StreamObject.get_data(self._stream)
        for name, settings in zip(self._filters, self._settings, strict=False):
            step = EncodedStreamObject()
            step.update({_FILTER: name, _SETTINGS: settings})
            # The method of the base class stores the bytes as they are.
            StreamObject.set_data(step, packed)
            yield step
            packed = step.get_data()


def _settings_of(stream: StreamObject, count: int) -> Sequence[PdfObject]:
    """Return the settings of each filter, as the library looks them up."""
    stored = stream.get(_SETTINGS)
    if stored is None:
        return list(repeat(NullObject(), count))
    return stored if isinstance(stored, ArrayObject) else [stored]
