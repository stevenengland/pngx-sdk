"""A real Paperless-ngx with its broker, shared by the whole tier."""

import json
import secrets
import time
from collections.abc import Iterator
from http.client import HTTPConnection, HTTPException

import pytest
from testcontainers.core.container import DockerContainer
from testcontainers.core.network import Network

from pngx_sdk._backend._connection import Connection

_PAPERLESS_IMAGE = "paperlessngx/paperless-ngx:3.6.3"
_REDIS_IMAGE = "redis:8-alpine"
_PORT = 8000
_ADMIN = "admin"
_START_TIMEOUT_SECONDS = 180
# Refused or cut off, not JSON, or JSON without a token: still starting.
_NOT_READY = (OSError, HTTPException, ValueError, KeyError)


def _request_token(host: str, port: int) -> str:
    connection = HTTPConnection(host, port, timeout=5)
    try:
        connection.request(
            "POST",
            "/api/token/",
            body=json.dumps({"username": _ADMIN, "password": _ADMIN}),
            headers={"Content-Type": "application/json"},
        )
        return str(json.load(connection.getresponse())["token"])
    finally:
        connection.close()


def _is_running(container: DockerContainer) -> bool:
    wrapped = container.get_wrapped_container()
    wrapped.reload()
    return str(wrapped.status) == "running"


def _await_token(host: str, port: int, container: DockerContainer) -> str:
    deadline = time.monotonic() + _START_TIMEOUT_SECONDS
    while time.monotonic() < deadline and _is_running(container):
        try:
            return _request_token(host, port)
        except _NOT_READY:
            time.sleep(1)
    stdout, stderr = container.get_logs()
    log = (stdout + stderr).decode("utf-8", errors="replace")[-2000:]
    raise TimeoutError(f"Paperless-ngx did not start:\n{log}")


@pytest.fixture(scope="session")
def paperless() -> Iterator[Connection]:
    with Network() as network:
        redis = DockerContainer(_REDIS_IMAGE).with_network(network)
        with redis.with_network_aliases("broker"):
            server = (
                DockerContainer(_PAPERLESS_IMAGE)
                .with_network(network)
                .with_env("PAPERLESS_REDIS", "redis://broker:6379")
                # The default is "::", which a host without IPv6 cannot bind.
                .with_env("PAPERLESS_BIND_ADDR", "0.0.0.0")
                .with_env("PAPERLESS_SECRET_KEY", secrets.token_urlsafe())
                .with_env("PAPERLESS_ADMIN_USER", _ADMIN)
                .with_env("PAPERLESS_ADMIN_PASSWORD", _ADMIN)
                .with_exposed_ports(_PORT)
            )
            with server:
                host = server.get_container_host_ip()
                port = int(server.get_exposed_port(_PORT))
                token = _await_token(host, port, server)
                yield Connection(f"http://{host}:{port}", token)
