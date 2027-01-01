"""A local HTTP server standing in for Paperless-ngx.

The contract tests talk HTTP to it instead of stubbing the client library, so
they hold for whichever library the factory picks.
"""

import json
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from http.server import BaseHTTPRequestHandler
from socketserver import ThreadingTCPServer
from typing import Any
from urllib.parse import parse_qsl, urlsplit

from tests.backend._sent_form import SentForm, read_form
from tests.backend._stub_route import StubRoute

# The default of half a second is what every shutdown would wait.
_POLL_SECONDS = 0.01
# As a status: read the request, then hang up without a word.
NO_ANSWER = 0
_CHANGES = ("POST", "PATCH")


@dataclass
class StubPaperless:
    """The answers to give, and the requests seen so far.

    ``status`` and ``body`` answer every request that no route matches.
    ``on_request`` is called with every request, before its answer.
    ``on_change`` is called when a change has arrived, before its answer.
    """

    status: int = 200
    headers: dict[str, str] = field(
        default_factory=lambda: {"X-Version": "3.6.3", "X-Api-Version": "10"}
    )
    body: bytes = b"{}"
    authorizations: list[str | None] = field(default_factory=list)
    routes: list[StubRoute] = field(default_factory=list)
    requests: list[StubRoute] = field(default_factory=list)
    url: str = ""
    on_request: Callable[[StubRoute], None] = lambda seen: None
    on_change: Callable[[], None] = lambda: None

    def answer(
        self,
        path: str,
        body: object,
        *,
        method: str = "GET",
        query: dict[str, str] | None = None,
        status: int = 200,
        headers: dict[str, str] | None = None,
        bare: bool = False,
    ) -> None:
        """Answer requests for ``path`` that carry at least ``query``.

        The latest answer that fits wins. ``bytes`` go out as they are,
        everything else as JSON. ``headers`` win over the usual ones, so a
        larger ``Content-Length`` cuts the answer off. An empty one leaves the
        header out. A ``bare`` answer is only for a request without a body.
        """
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        route = StubRoute(
            method, path, query or {}, status, raw, headers or {}, bare=bare
        )
        self.routes.insert(0, route)

    def queries_for(self, path: str) -> list[dict[str, str]]:
        """The query of each request for ``path``, in order."""
        return [seen.query for seen in self.requests if seen.path == path]

    def changes_for(self, path: str) -> list[Any]:
        """The JSON object of each change sent to ``path``, in order."""
        return [
            json.loads(seen.sent)
            for seen in self.requests
            if seen.method in _CHANGES and seen.path == path
        ]

    def forms_for(self, path: str) -> list[SentForm]:
        """The form of each upload to ``path``, in order.

        A request without a body only asks for a right.
        """
        return [
            read_form(seen.sent)
            for seen in self.requests
            if seen.path == path and seen.sent
        ]

    def respond_to(self, method: str, target: str, sent: bytes) -> StubRoute:
        """Record a request and choose its answer."""
        parts = urlsplit(target)
        query = dict(parse_qsl(parts.query))
        seen = StubRoute(method, parts.path, query, sent=sent)
        self.requests.append(seen)
        self.on_request(seen)
        if method in _CHANGES:
            self.on_change()
        for route in self.routes:
            if route.matches(seen):
                return route
        return replace(seen, status=self.status, body=self.body)


class _Handler(BaseHTTPRequestHandler):
    """Answer every request with the stub it is bound to."""

    stub: StubPaperless

    def do_GET(self) -> None:
        self._respond()

    def do_POST(self) -> None:
        self._respond()

    def do_PATCH(self) -> None:
        self._respond()

    def do_OPTIONS(self) -> None:
        self._respond()

    def _respond(self) -> None:
        self.stub.authorizations.append(self.headers.get("Authorization"))
        sent = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        answer = self.stub.respond_to(self.command, self.path, sent)
        if answer.status == NO_ANSWER:
            return
        self.send_response(answer.status)
        headers = {
            "Content-Type": "application/json",
            "Content-Length": str(len(answer.body)),
            **self.stub.headers,
            **answer.headers,
        }
        for name, content in headers.items():
            if content:
                self.send_header(name, content)
        self.end_headers()
        self.wfile.write(answer.body)

    def log_message(self, format: str, *args: object) -> None:
        """Keep the test output free of access logs."""


class _Server(ThreadingTCPServer):
    """A plain TCP server, because ``HTTPServer`` looks up its own host name.

    That reverse lookup takes seconds on some macOS hosts.
    """

    daemon_threads = True


@contextmanager
def serve(stub: StubPaperless) -> Iterator[StubPaperless]:
    """Serve ``stub`` on a free local port and fill in its ``url``."""
    handler = type("BoundHandler", (_Handler,), {"stub": stub})
    with _Server(("127.0.0.1", 0), handler) as server:
        stub.url = f"http://127.0.0.1:{server.server_address[1]}"
        threading.Thread(
            target=server.serve_forever, args=(_POLL_SECONDS,), daemon=True
        ).start()
        try:
            yield stub
        finally:
            server.shutdown()
