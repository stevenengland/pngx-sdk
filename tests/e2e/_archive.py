"""Filling a real Paperless-ngx with invented data, past ``pngx``."""

import json
import time
import uuid
from typing import Any
from urllib.request import Request, urlopen

from pngx_sdk._backend._connection import Connection

_CONSUME_TIMEOUT_SECONDS = 120


class Archive:
    """The REST API of the server, as far as the tests need it."""

    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def create(self, kind: str, **entry: Any) -> dict[str, Any]:
        """Create an entry such as a correspondent and return it."""
        created: dict[str, Any] = self._send(
            f"/api/{kind}/", json.dumps(entry).encode(), "application/json"
        )
        return created

    def upload(self, text: str, **metadata: str) -> int:
        """Store a text file as a document and return its id."""
        boundary = uuid.uuid4().hex
        parts = [
            f'name="{name}"\r\n\r\n{setting}' for name, setting in metadata.items()
        ]
        parts.append(
            f'name="document"; filename="{boundary}.txt"\r\n'
            f"Content-Type: text/plain\r\n\r\n{text}"
        )
        body = "".join(
            f"--{boundary}\r\nContent-Disposition: form-data; {part}\r\n"
            for part in parts
        )
        task_id = self._send(
            "/api/documents/post_document/",
            f"{body}--{boundary}--\r\n".encode(),
            f"multipart/form-data; boundary={boundary}",
        )
        return self._await_document(task_id)

    def _await_document(self, task_id: str) -> int:
        deadline = time.monotonic() + _CONSUME_TIMEOUT_SECONDS
        while time.monotonic() < deadline:
            for task in self._send(f"/api/tasks/?task_id={task_id}")["results"]:
                if task["status"] == "success":
                    return int(task["related_document_ids"][0])
                assert task["status"] != "failure", task
            time.sleep(0.5)
        raise TimeoutError("Paperless-ngx did not store the document")

    def _send(
        self, path: str, body: bytes | None = None, content_type: str = ""
    ) -> Any:
        headers = {
            "Authorization": f"Token {self._connection.token}",
            "Accept": "application/json; version=10",
            **({"Content-Type": content_type} if body else {}),
        }
        request = Request(f"{self._connection.url}{path}", body, headers)
        with urlopen(request, timeout=30) as response:
            return json.load(response)
