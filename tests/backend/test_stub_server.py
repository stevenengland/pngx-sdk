import json
import socket
from urllib.request import Request, urlopen

import pytest
from mockito import when

from tests.backend._stub_server import StubPaperless, serve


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

    with serve(stub):
        with urlopen(Request(f"{stub.url}{target}", method=method)) as response:
            answer = json.load(response)

    assert answer == expected
