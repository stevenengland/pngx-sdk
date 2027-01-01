"""Noticing that the library has left a form object out of a page.

It goes on without the text of the form and only writes a log record.
"""

import logging
import threading
from types import TracebackType
from typing import Self

# The logger and the beginnings of its two records for a form that it drops.
_SOURCE = "pypdf._page"
_DROPPED = ("Impossible to decode XFormObject", "Exceeded %(limit)d form XObject")


class DroppedForms(logging.Handler):
    """Listens to the library while this thread reads a page.

    Attributes:
        seen: Whether the library has dropped a form.
    """

    def __init__(self) -> None:
        super().__init__()
        self.seen = False
        self._reader = threading.get_ident()

    def __enter__(self) -> Self:
        logging.getLogger(_SOURCE).addHandler(self)
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        logging.getLogger(_SOURCE).removeHandler(self)

    def emit(self, record: logging.LogRecord) -> None:
        # A read that was given up on goes on in its thread and is not ours.
        if threading.get_ident() == self._reader:
            self.seen = self.seen or str(record.msg).startswith(_DROPPED)
