"""Keyrings for the tests. ``PYTHON_KEYRING_BACKEND`` chooses one of them.

``pngx`` accepts the keyrings of the system only. The fakes therefore derive
from one of them and replace everything that would reach it.
"""

import logging
import threading
from collections.abc import Callable

from keyring import backend, core
from keyring.backend import KeyringBackend
from keyring.backends import SecretService, chainer
from keyring.compat import properties
from keyring.errors import KeyringLocked, PasswordDeleteError
from mockito import when


class _Entries:
    """Holds the entries of one test and a record of what was asked."""

    entries: dict[tuple[str, str], str] = {}
    requests: list[str] = []
    interruptions: list[Callable[[], object]] = []

    def set_password(self, service: str, username: str, password: str) -> None:
        self.answer("set")
        self.entries[service, username] = password

    def delete_password(self, service: str, username: str) -> None:
        self.answer("delete")
        if self.entries.pop((service, username), None) is None:
            raise PasswordDeleteError(service)

    def answer(self, request: str) -> None:
        """Take a request. A subclass fails here or has another side effect.

        Something can happen first, once for each entry of ``interruptions``.
        """
        self.requests.append(request)
        if self.interruptions:
            self.interruptions.pop()()


class _ReadableEntries(_Entries):
    @properties.classproperty
    def priority(cls) -> float:
        return 5

    def get_password(self, service: str, username: str) -> str | None:
        self.answer("get")
        return self.entries.get((service, username))


class WorkingKeyring(_ReadableEntries, SecretService.Keyring):
    """Gives back what it was given."""


class ForeignKeyring(_ReadableEntries, KeyringBackend):
    """A plugin that works well. It could still ask on the terminal."""

    requests: list[str] = []

    @properties.classproperty
    def priority(cls) -> float:
        return 9


class ForgetfulKeyring(WorkingKeyring):
    """Takes a key and has none afterwards."""

    def set_password(self, service: str, username: str, password: str) -> None:
        """Lose the password without a word."""


class LockedKeyring(WorkingKeyring):
    """Stays locked, and its error quotes what it must not."""

    def answer(self, request: str) -> None:
        raise KeyringLocked("sesame")


class ReadOnlyKeyring(WorkingKeyring):
    """Fails on a change with an error that is not one of the library."""

    def answer(self, request: str) -> None:
        if request != "get":
            raise OSError("sesame")


class HoardingKeyring(WorkingKeyring):
    """Never deletes an entry."""

    def answer(self, request: str) -> None:
        if request == "delete":
            raise PasswordDeleteError("sesame")


class EmptyChain(chainer.ChainerBackend):
    """What the library picks on a machine without any keyring.

    It takes a question for an entry, has none, and fails only when it has to
    keep one.
    """

    @properties.classproperty
    def backends(cls) -> list[KeyringBackend]:
        return []


class SilentKeyring(WorkingKeyring):
    """Waits for a person who never comes."""

    def answer(self, request: str) -> None:
        threading.Event().wait()


class ChattyKeyring(WorkingKeyring):
    """Writes to the log of the library, as its own code and its plugins do."""

    def answer(self, request: str) -> None:
        logging.getLogger("keyring").error("sesame")


def offer(*keyrings: type[KeyringBackend]) -> None:
    """Let the library find these on the machine, and nothing it really has."""
    installed = [found() for found in keyrings]
    when(backend).get_all_keyring().thenReturn(installed)
    when(core).load_config().thenReturn(None)
