import json
import socket
from http.client import RemoteDisconnected
from urllib.request import Request, urlopen

import pytest
from mockito import when

from tests.backend._stub_server import NO_ANSWER, StubPaperless, serve


def test_starting_looks_up_no_host_name() -> None:
    """A reverse lookup of the loopback address takes seconds on some macOS hosts."""
    when(socket).gethostbyaddr(...).thenRaise(AssertionError("looked up a host name"))

    with serve(StubPaperless()) as stub:
        assert stub.url.startswith("http://127.0.0.1:")


@pytest.mark.parametrize(
    ("method", "target", "expected"),
    [
        ("GET", "/api/tags/", "all"),
        ("GET", "/api/tags/?page=2&page_size=20", "second page"),
        ("POST", "/api/tags/", "created"),
        ("PATCH", "/api/tags/", "changed"),
        ("OPTIONS", "/api/tags/", "described"),
        ("GET", "/api/elsewhere/", {}),
    ],
)
def test_answers_by_method_path_and_query(
    method: str, target: str, expected: object
) -> None:
    stub = StubPaperless()
    stub.answer("/api/tags/", "all")
    stub.answer("/api/tags/", "second page", query={"page": "2"})
    stub.answer("/api/tags/", "created", method="POST")
    stub.answer("/api/tags/", "changed", method="PATCH")
    stub.answer("/api/tags/", "described", method="OPTIONS")

    with serve(stub):
        with urlopen(Request(f"{stub.url}{target}", method=method)) as response:
            answer = json.load(response)

    assert answer == expected


def test_a_change_is_recorded_even_when_the_server_hangs_up() -> None:
    stub = StubPaperless()
    stub.answer("/api/tags/", b"", method="POST", status=NO_ANSWER)

    with serve(stub), pytest.raises(RemoteDisconnected):
        urlopen(f"{stub.url}/api/tags/", data=b'{"name": "Tax"}')

    assert stub.changes_for("/api/tags/") == [{"name": "Tax"}]
