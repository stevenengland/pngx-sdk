"""``upload``: every way a sent file can end, and taking up the waiting."""

import pathlib
from collections.abc import Callable

import pytest

from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun
from tests.cli._upload_archive import NEW_DOCUMENT, take_uploads

Pngx = Callable[..., FinishedRun]


@pytest.fixture(autouse=True)
def archive(paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")
    take_uploads(paperless)


@pytest.fixture
def send(pngx: Pngx, tmp_path: pathlib.Path) -> Callable[..., FinishedRun]:
    """Upload a file and ask for its task once."""
    path = tmp_path / "bill.pdf"
    path.write_bytes(b"%PDF-1.7 invented")
    return lambda *flags: pngx(
        "upload", str(path), *flags, "--apply", "--wait", "0", "--json"
    )


def test_metadata_that_cannot_be_read_is_no_failure(
    send: Callable[[], FinishedRun], paperless: StubPaperless
) -> None:
    paperless.answer(NEW_DOCUMENT, {"detail": "No."}, status=403)

    run = send()

    assert (run.exit_code, run.item["id"], run.item["outcome"]) == (0, 31, "created")
    assert run.envelope["warnings"][0]["code"] == "unread_document"
