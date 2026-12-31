"""Filling a real Paperless-ngx with invented data, past ``pngx``."""

import json
import time
import uuid
from dataclasses import replace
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

    def upload(self, letter: str | bytes, **metadata: str) -> int:
        """Store a text file, or a PDF from its bytes, and return the document id."""
        boundary = uuid.uuid4().hex
        raw = letter if isinstance(letter, bytes) else letter.encode()
        suffix, kind = (
            ("pdf", "application/pdf")
            if isinstance(letter, bytes)
            else ("txt", "text/plain")
        )
        parts = [
            f'name="{name}"\r\n\r\n{setting}\r\n' for name, setting in metadata.items()
        ]
        parts.append(
            f'name="document"; filename="{boundary}.{suffix}"\r\n'
            f"Content-Type: {kind}\r\n\r\n"
        )
        body = "".join(
            f"--{boundary}\r\nContent-Disposition: form-data; {part}" for part in parts
        )
        task_id = self._send(
            "/api/documents/post_document/",
            b"%s%s\r\n--%s--\r\n" % (body.encode(), raw, boundary.encode()),
            f"multipart/form-data; boundary={boundary}",
        )
        return self._await_document(task_id)

    def read(self, path: str) -> dict[str, Any]:
        """Return the JSON object at ``path``."""
        answer: dict[str, Any] = self._send(path)
        return answer

    def reader(self, permission: str = "view_document") -> Connection:
        """Create a user with one permission, who sees nothing of this one."""
        login = {"username": uuid.uuid4().hex, "password": uuid.uuid4().hex}
        self.create("users", **login, user_permissions=[permission])
        token = self._send(
            "/api/token/", json.dumps(login).encode(), "application/json"
        )
        return replace(self._connection, token=token["token"])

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
