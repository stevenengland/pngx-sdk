"""The address of a server, checked and in one spelling."""

import ipaddress
from dataclasses import dataclass
from types import MappingProxyType
from typing import Self
from urllib.parse import SplitResult, urlsplit

_DEFAULT_PORTS = MappingProxyType({"http": 80, "https": 443})


@dataclass(frozen=True, slots=True)
class ServerAddress:
    """A usable address. Two spellings of one server compare equal.

    Attributes:
        url: Lower-case scheme and host, no default port, no trailing slash.
        host: The host alone.
    """

    url: str
    host: str

    @classmethod
    def parse(cls, text: str) -> Self:
        """Check an address and bring it into its one spelling.

        Args:
            text: What the user wrote.

        Returns:
            The address.

        Raises:
            ValueError: When it cannot be used. The message never quotes the
                address, because it may contain a password.
        """
        address = text.strip()
        if not address.lower().startswith(("http://", "https://")):
            raise ValueError("must start with http:// or https://")
        parts = _split(address)
        if "@" in parts.netloc:
            raise ValueError("must not contain a user name or password")
        host = (parts.hostname or "").lower()
        if not _is_host(host) or not _is_plain(address):
            raise ValueError("is not a valid address")
        location = _authority(parts, host) + parts.path.rstrip("/")
        return cls(f"{parts.scheme}://{location}", host)

    @property
    def exposes_token(self) -> bool:
        """Whether a token travels unencrypted to another machine."""
        return self.url.startswith("http:") and not _is_local(self.host)


def _is_host(host: str) -> bool:
    """Tell a host from a typing error.

    A name that ends in a number is an IPv4 address, as in every browser.
    ``0177.0.0.1`` is refused, because programs disagree on what it means.
    """
    labels = host.removesuffix(".").split(".")
    if ":" in host or labels[-1].isdecimal():
        return _is_ip_address(host)
    return all(labels)


def _is_ip_address(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True


def _split(address: str) -> SplitResult:
    try:
        parts = urlsplit(address)
    except ValueError:
        raise ValueError("is not a valid address") from None
    return parts


def _authority(parts: SplitResult, host: str) -> str:
    shown = f"[{host}]" if ":" in host else host
    try:
        port = parts.port
    except ValueError:
        raise ValueError("has no valid port") from None
    if port is None or port == _DEFAULT_PORTS[parts.scheme]:
        return shown
    return f"{shown}:{port}"


def _is_plain(address: str) -> bool:
    return address.isprintable() and not set(address) & set(" ?#")


def _is_local(host: str) -> bool:
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return host == "localhost" or host.endswith(".localhost")
