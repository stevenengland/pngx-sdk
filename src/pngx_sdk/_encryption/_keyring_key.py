"""The key in the keyring of the system, without its failures."""

import importlib
import threading
from concurrent.futures import Future
from dataclasses import dataclass
from functools import cached_property

_LIBRARY_USER = "pngx_sdk._encryption._system_keyring"


@dataclass(frozen=True)
class KeyringKey:
    """Asks the keyring and takes every failure for a missing key.

    Attributes:
        seconds: How long to wait. A locked keyring may ask a person for its
            password, and on a machine without a screen nobody answers.
    """

    seconds: float = 30

    @cached_property
    def existing(self) -> bytes | None:
        """The key, or ``None`` without one. The keyring is asked only once."""
        return self._ask("read_key")

    def existing_or_new(self) -> bytes | None:
        """Return the key after making one if there is none.

        Returns:
            The key, or ``None`` when the keyring cannot keep one.
        """
        return self._ask("read_or_create_key")

    def _ask(self, operation: str) -> bytes | None:
        answer = Future[bytes | None]()
        # Nothing can stop the library. A daemon thread does not keep the
        # process alive.
        threading.Thread(target=_settle, args=(answer, operation), daemon=True).start()
        try:
            return answer.result(self.seconds)
        except TimeoutError:
            return None


def _settle(answer: Future[bytes | None], operation: str) -> None:
    try:
        # Loaded late, because most runs need no keyring and it takes time.
        key = getattr(importlib.import_module(_LIBRARY_USER), operation)()
    except Exception:
        # Every system has errors of its own, and they can quote the key.
        key = None
    answer.set_result(key)
