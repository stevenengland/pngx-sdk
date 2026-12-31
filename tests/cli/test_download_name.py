"""The file name comes from the server, so nobody can rely on it."""

import pathlib
from collections.abc import Callable

import pytest

from tests.backend._canned_answers import DOCUMENT, DOWNLOAD, file_headers
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]


@pytest.mark.parametrize(
    ("proposed", "expected"),
    [
        (
            "Gr\u00fc\u00dfe \u65e5\u672c \u20ac.pdf",
            "Gr\u00fc\u00dfe \u65e5\u672c \u20ac.pdf",
        ),
        ("../../.ssh/authorized_keys", "authorized_keys"),
        ("/etc/passwd", "passwd"),
        (r"C:\Windows\system.ini", "system.ini"),
        ("advance\x1b[2J\u202efdp.exe\n.pdf", "advance[2Jfdp.exe .pdf"),
        ('a<b>c:d"e|f?g*h.pdf', "a-b-c-d-e-f-g-h.pdf"),
        ("advance.pdf. .", "advance.pdf"),
        (".bashrc", "bashrc"),
        ("CON.pdf", "_CON.pdf"),
        ("lpt\u00b9", "_lpt\u00b9"),
        ("Contract.pdf", "Contract.pdf"),
        ("..", "document-1423"),
        ("letters/", "document-1423"),
        ("\x00", "document-1423"),
    ],
)
def test_the_file_stays_in_the_directory_under_a_safe_name(
    pngx: Pngx,
    paperless: StubPaperless,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
    proposed: str,
    expected: str,
) -> None:
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")
    paperless.answer(DOCUMENT, {"id": 1423})
    paperless.answer(DOWNLOAD, b"%PDF", headers=file_headers(proposed))
    folder = tmp_path / "current"
    folder.mkdir()

    run = pngx("download", "1423", "--output", str(folder), "--json")

    assert run.exit_code == 0
    assert run.item["file"] == str(folder / expected)
    assert [each.name for each in folder.iterdir()] == [expected]
    assert sorted(each.name for each in tmp_path.iterdir()) == ["current"]
