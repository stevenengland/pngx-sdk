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
_WORDS = ("Garten", "Fenster", "Treppe", "Keller")


@pytest.fixture(scope="module")
def scan_id(other_paperless: Connection) -> int:
    """The scan, stored once, because this server refuses it a second time."""
    return Archive(other_paperless).upload(_SCAN.read_bytes(), title="Scan")


def test_pages_the_server_did_not_read_show_as_sparse_text(
    other_paperless: Connection, scan_id: int
) -> None:
    shown = run_json(other_paperless, "show", str(scan_id), "--text")

    found = shown["items"][0]
    assert shown["exit_code"] == 0
    assert [warning["code"] for warning in shown["warnings"]] == ["sparse_text"]
    assert found["page_count"] == 4
    assert [word in found["text"] for word in _WORDS] == [True, True, False, False]


def test_the_text_by_page_names_exactly_the_pages_that_were_not_read(
    other_paperless: Connection, scan_id: int
) -> None:
    shown = run_json(other_paperless, "show", str(scan_id), "--text", "--by-page")

    pages = shown["items"][0]["pages"]
    warnings = shown["warnings"]
    assert shown["exit_code"] == 0
    assert [page["number"] for page in pages] == [1, 2, 3, 4]
    found = [word in page["text"] for word, page in zip(_WORDS, pages, strict=True)]
    assert found == [True, True, False, False]
    assert [warning["code"] for warning in warnings] == ["pages_without_text"]
    assert "Pages without text: 3, 4." in warnings[0]["message"]
