"""Keyrings for the tests. ``PYTHON_KEYRING_BACKEND`` chooses one of them."""

import threading

from keyring.backend import KeyringBackend
from keyring.compat import properties
from keyring.errors import KeyringLocked


class _KeyringWithEntries(KeyringBackend):
    """Holds the entries of one test and a record of what was asked."""

    entries: dict[tuple[str, str], str] = {}
    requests: list[str] = []

    @properties.classproperty
    def priority(cls) -> float:
        return 5

    def set_password(self, service: str, username: str, password: str) -> None:
        self.requests.append("set")
        self.entries[service, username] = password


class WorkingKeyring(_KeyringWithEntries):
    """Gives back what it was given."""

    def get_password(self, service: str, username: str) -> str | None:
        self.requests.append("get")
        return self.entries.get((service, username))


class PlainFileKeyring(WorkingKeyring):
    """Stands for a backend that the library does not recommend."""

    @properties.classproperty
    def priority(cls) -> float:
        return 0.5


class ForgetfulKeyring(WorkingKeyring):
    """Takes a key and has none afterwards."""

    def set_password(self, service: str, username: str, password: str) -> None:
        """Lose the password without a word."""


class LockedKeyring(WorkingKeyring):
    """Stays locked, and its error quotes what it must not."""

    def get_password(self, service: str, username: str) -> str | None:
        raise KeyringLocked("sesame")


class ReadOnlyKeyring(WorkingKeyring):
    """Fails on a new entry with an error that is not one of the library."""

    def set_password(self, service: str, username: str, password: str) -> None:
        raise OSError(password)


class SilentKeyring(WorkingKeyring):
    """Waits for a person who never comes."""

    def get_password(self, service: str, username: str) -> str | None:
        threading.Event().wait()
        return super().get_password(service, username)
