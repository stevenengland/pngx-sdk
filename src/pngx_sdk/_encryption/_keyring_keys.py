"""The keys in the keyring of the system, without its failures."""

import importlib
import threading
from collections.abc import Callable
from concurrent.futures import Future
from dataclasses import dataclass, field
from types import ModuleType

_LIBRARY_USER = "pngx_sdk._encryption._system_keyring"


@dataclass(frozen=True)
class KeyringKeys:
    """Asks the keyring and takes every failure for a missing key.

    Attributes:
        seconds: How long to wait. A locked keyring may ask a person for its
            password, and on a machine without a screen nobody answers.
    """

    seconds: float = 30
    _known: dict[str, bytes | None] = field(
        default_factory=dict, init=False, repr=False, compare=False
    )

    def is_open(self) -> bool:
        """Whether there is a keyring that answers, once a person has unlocked it."""
        return self._ask(lambda library: library.answer_once()) is not None

    def create(self) -> tuple[str, bytes] | None:
        """Make a random key under a random id.

        Returns:
            The id and the key, or ``None`` when the keyring cannot keep one.
        """
        return self._ask(lambda library: library.create_key())

    def read(self, key_id: str) -> bytes | None:
        """Return the key with an id, or ``None`` without one.

        The keyring is asked for it only once.
        """
        if key_id not in self._known:
            self._known[key_id] = self._ask(lambda library: library.read_key(key_id))
        return self._known[key_id]

    def delete(self, key_id: str) -> None:
        """Delete the key with an id, if the keyring lets that happen."""
        self._ask(lambda library: library.delete_key(key_id))

    def _ask[Found](self, request: Callable[[ModuleType], Found]) -> Found | None:
        answer = Future[Found | None]()
        # Nothing can stop the library. A daemon thread does not keep the
        # process alive.
        threading.Thread(target=_settle, args=(answer, request), daemon=True).start()
        try:
            return answer.result(self.seconds)
        except TimeoutError:
            return None


def _settle[Found](
    answer: Future[Found | None], request: Callable[[ModuleType], Found]
) -> None:
    try:
        # Loaded late, because most runs need no keyring and it takes time.
        found = request(importlib.import_module(_LIBRARY_USER))
    except Exception:
        # Every system has errors of its own, and they can quote the key.
        answer.set_result(None)
    else:
        answer.set_result(found)
