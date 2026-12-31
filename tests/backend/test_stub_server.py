import socket

from mockito import when

from tests.backend._stub_server import StubPaperless, serve


def test_starting_looks_up_no_host_name() -> None:
    """A reverse lookup of the loopback address takes seconds on some macOS hosts."""
    when(socket).gethostbyaddr(...).thenRaise(AssertionError("looked up a host name"))

    with serve(StubPaperless()) as stub:
        assert stub.url.startswith("http://127.0.0.1:")
