"""A real Paperless-ngx with its broker, shared by the whole tier."""

import json
import pathlib
import secrets
import time
from collections.abc import Iterator
from contextlib import contextmanager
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
# The files of a group share the servers of one worker. The groups take about
# the same time. A file without an entry joins the first one.
_FIRST_GROUP = "e2e-changes"
_GROUPS = {
    "test_search.py": "e2e-search",
    "test_search_conditions.py": "e2e-search",
    "test_search_language.py": "e2e-documents",
    "test_show_and_download.py": "e2e-documents",
    "test_show_sparse_text.py": "e2e-documents",
    "test_upload.py": "e2e-documents",
}
# Refused or cut off, not JSON, or JSON without a token: still starting.
_NOT_READY = (OSError, HTTPException, ValueError, KeyError)


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Keep parallel workers from starting more servers than there are groups."""
    for item in items:
        if item.path.parent == pathlib.Path(__file__).parent:
            group = _GROUPS.get(item.path.name, _FIRST_GROUP)
            item.add_marker(pytest.mark.xdist_group(group))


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


@contextmanager
def _serving(network: Network, database: int, **settings: str) -> Iterator[Connection]:
    server = (
        DockerContainer(_PAPERLESS_IMAGE)
        .with_network(network)
        .with_env("PAPERLESS_REDIS", f"redis://broker:6379/{database}")
        # The default is "::", which a host without IPv6 cannot bind.
        .with_env("PAPERLESS_BIND_ADDR", "0.0.0.0")
        .with_env("PAPERLESS_SECRET_KEY", secrets.token_urlsafe())
        .with_env("PAPERLESS_ADMIN_USER", _ADMIN)
        .with_env("PAPERLESS_ADMIN_PASSWORD", _ADMIN)
        .with_exposed_ports(_PORT)
    )
    for name, setting in settings.items():
        server.with_env(name, setting)
    with server:
        host = server.get_container_host_ip()
        port = int(server.get_exposed_port(_PORT))
        token = _await_token(host, port, server)
        yield Connection(f"http://{host}:{port}", token)


@pytest.fixture(scope="session")
def broker_network() -> Iterator[Network]:
    with Network() as network:
        redis = DockerContainer(_REDIS_IMAGE).with_network(network)
        with redis.with_network_aliases("broker"):
            yield network


@pytest.fixture(scope="session")
def paperless(broker_network: Network) -> Iterator[Connection]:
    with _serving(
        broker_network, database=0, PAPERLESS_OCR_LANGUAGE="eng"
    ) as connection:
        yield connection


@pytest.fixture(scope="session")
def other_paperless(broker_network: Network) -> Iterator[Connection]:
    """A second server, for what depends on settings.

    Its language is German, it reads only the first two pages of a scan, and it
    refuses a file it already has.
    """
    with _serving(
        broker_network,
        database=1,
        PAPERLESS_OCR_LANGUAGE="deu",
        PAPERLESS_OCR_PAGES="2",
        PAPERLESS_CONSUMER_DELETE_DUPLICATES="true",
    ) as connection:
        yield connection
