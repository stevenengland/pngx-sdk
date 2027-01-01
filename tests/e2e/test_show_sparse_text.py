"""A scan whose later pages the server did not read, with a real server."""

import pathlib

import pytest

from pngx_sdk._backend._connection import Connection
from tests.e2e._archive import Archive
from tests.e2e._json_run import run_json

# The first test of the tier waits for the containers.
pytestmark = [pytest.mark.e2e, pytest.mark.timeout(300)]

_ASSETS = pathlib.Path(__file__).parents[1] / "assets"
# One word per page in large letters, as an image without a text layer.
_SCAN = _ASSETS / "scan_of_four_pages.pdf"


def test_pages_the_server_did_not_read_show_as_sparse_text(
    other_paperless: Connection,
) -> None:
    scan_id = Archive(other_paperless).upload(_SCAN.read_bytes(), title="Scan")

    shown = run_json(other_paperless, "show", str(scan_id), "--text")

    found = shown["items"][0]
    assert shown["exit_code"] == 0
    assert [warning["code"] for warning in shown["warnings"]] == ["sparse_text"]
    assert found["page_count"] == 4
    words = ("Garten", "Fenster", "Treppe", "Keller")
    assert [word in found["text"] for word in words] == [True, True, False, False]
