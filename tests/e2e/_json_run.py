"""Running ``pngx`` with ``--json`` as an agent does."""

import json
import os
import pathlib
import subprocess
import sys
from typing import Any

from pngx_sdk._backend._connection import Connection


def run_json(
    connection: Connection, *arguments: str, folder: pathlib.Path | None = None
) -> dict[str, Any]:
    """Run a command in ``folder`` and return its JSON object and exit code."""
    finished = subprocess.run(
        [sys.executable, "-m", "pngx_sdk", *arguments, "--json"],
        env={
            **os.environ,
            "PNGX_URL": connection.url,
            "PNGX_TOKEN": connection.token,
            "PYTHONIOENCODING": "utf-8",
        },
        cwd=folder,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert connection.token not in finished.stdout + finished.stderr
    envelope: dict[str, Any] = json.loads(finished.stdout)
    return {**envelope, "exit_code": finished.returncode}
