"""A local HTTP server standing in for Paperless-ngx.

The contract tests talk HTTP to it instead of stubbing the client library, so
they hold for whichever library the factory picks.
"""

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler
from socketserver import ThreadingTCPServer

# The default of half a second is what every shutdown would wait.
_POLL_SECONDS = 0.01


@dataclass
class StubPaperless:
    """The answer to give, and the credentials seen so far."""

    status: int = 200
    headers: dict[str, str] = field(
        default_factory=lambda: {"X-Version": "3.6.3", "X-Api-Version": "10"}
    )
    body: bytes = b"{}"
    authorizations: list[str | None] = field(default_factory=list)
    url: str = ""


class _Handler(BaseHTTPRequestHandler):
    """Answer every GET request with the stub it is bound to."""

    stub: StubPaperless

    def do_GET(self) -> None:
        self.stub.authorizations.append(self.headers.get("Authorization"))
        self.send_response(self.stub.status)
        for name, content in self.stub.headers.items():
            self.send_header(name, content)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(self.stub.body)))
        self.end_headers()
        self.wfile.write(self.stub.body)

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
