"""``show --text --by-page``: the text of each page, read from the PDF."""

import pathlib
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from typing import Any

import pytest

from pngx_sdk._pdf._read_limits import (  # private-import-allow: no command waits a minute in a test
    ReadLimits,
)
from pngx_sdk._pdf._read_pages import (  # private-import-allow: no command waits a minute in a test
    read_pages,
)
from tests.backend._canned_answers import (
    DOCUMENT,
    DOWNLOAD,
    file_headers,
    full_document,
)
from tests.backend._stub_route import StubRoute
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun
from tests.pdf._built_pdf import (
    UNREADABLE_PAGE,
    page_with,
    pdf_of,
    pdf_with,
    pdf_with_slow_fonts,
)

Pngx = Callable[..., FinishedRun]
Store = Callable[[bytes], None]
_BY_PAGE = ("show", "1423", "--text", "--by-page")
_CLOSED = pathlib.Path(__file__).parents[1] / "assets" / "encrypted_needs_password.pdf"


@pytest.fixture(autouse=True)
def store(paperless: StubPaperless, logged_in: None) -> Store:
    """Put a file into the archive. The first one has three pages."""

    def put(raw: bytes) -> None:
        # A download asks for the id alone first.
        paperless.answer(DOCUMENT, {"id": 1423}, query={"fields": "id"})
        paperless.answer(DOWNLOAD, raw, headers=file_headers("scan.pdf"))

    paperless.answer(DOCUMENT, full_document(page_count=None))
    put(pdf_of("Garten\nTreppe", "", "Keller"))
    return put


def _numbers(run: FinishedRun) -> list[int]:
    assert run.exit_code == 0
    return [page["number"] for page in run.item["pages"]]


def _only_warning(run: FinishedRun) -> tuple[str, str]:
    warnings = run.envelope["warnings"]
    assert len(warnings) == 1
    return warnings[0]["code"], warnings[0]["message"]


def test_the_text_form_shows_each_page_below_its_number(pngx: Pngx) -> None:
    run = pngx(*_BY_PAGE)

    assert run.exit_code == 0
    assert run.stdout.endswith(
        "\n\nText by page from the PDF, 19 characters:\n"
        "Page 1:\n    Garten\n    Treppe\nPage 2:\nPage 3:\n    Keller\n"
    )


def test_json_has_the_pages_and_says_where_they_come_from(pngx: Pngx) -> None:
    item = pngx(*_BY_PAGE, "--json").item

    assert item["pages"] == [
        {"number": 1, "text": "Garten\nTreppe"},
        {"number": 2, "text": ""},
        {"number": 3, "text": "Keller"},
    ]
    assert item["text_source"] == "pdf"
    assert (item["text_length"], item["text_shortened"]) == (19, False)
    assert item["page_count"] is None
    assert "text" not in item


def test_the_file_is_the_one_of_download_and_the_stored_text_stays(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    pngx(*_BY_PAGE)

    assert paperless.queries_for(DOWNLOAD) == [{}]
    asked = [query["fields"] for query in paperless.queries_for(DOCUMENT)]
    assert asked
    assert not any("content" in fields for fields in asked)


def test_without_the_flag_no_file_is_downloaded(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    paperless.answer(DOCUMENT, full_document(content="Garten"))

    run = pngx("show", "1423", "--text", "--json")

    assert run.item["text"] == "Garten"
    assert "text_source" not in run.item
    assert paperless.queries_for(DOWNLOAD) == []


def test_a_warning_names_every_page_without_text(
    pngx: Pngx,
    paperless: StubPaperless,
    store: Store,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PNGX_SPARSE_TEXT_LIMIT", "9000")
    paperless.answer(DOCUMENT, full_document(page_count=4))
    store(pdf_of("Garten", "", "Keller", " "))

    run = pngx(*_BY_PAGE, "--json")

    assert run.exit_code == 0
    code, message = _only_warning(run)
    assert code == "pages_without_text"
    assert "Pages without text: 2, 4." in message
    assert "`pngx download 1423`" in message
    assert message in run.stderr
    assert run.item["pages"][3] == {"number": 4, "text": ""}


def test_a_document_cannot_imitate_a_page_line(pngx: Pngx, store: Store) -> None:
    store(pdf_of("Garten\x0bPage 7:\rPage 8:\nPage 9:\x1b[2J"))

    shown = pngx(*_BY_PAGE).stdout

    lines = shown.partition("characters:\n")[2].splitlines()
    assert lines[0] == "Page 1:"
    assert len(lines) > 1
    assert all(line.startswith("    ") for line in lines[1:])
    assert "\x1b" not in shown


@pytest.mark.parametrize(
    ("pages", "numbers", "warned"), [("3", [3], False), ("2-3", [2, 3], True)]
)
def test_only_the_chosen_pages_are_read_and_checked(
    pngx: Pngx, store: Store, pages: str, numbers: list[int], warned: bool
) -> None:
    store(pdf_with(UNREADABLE_PAGE, page_with(""), page_with("Keller")))

    run = pngx(*_BY_PAGE, "--pages", pages, "--json")

    assert _numbers(run) == numbers
    assert bool(run.envelope["warnings"]) is warned
    assert run.item["text_length"] == len("Keller")


@pytest.mark.parametrize("pages", ["0", "4", "2-4", "3-2"])
def test_a_page_the_file_lacks_is_a_wrong_value(pngx: Pngx, pages: str) -> None:
    run = pngx(*_BY_PAGE, "--pages", pages, "--json")

    error = run.envelope["error"]
    assert (run.exit_code, error["code"], error["retry"]) == (4, "invalid_value", False)
    assert "1 to 3" in error["message"]
    assert "pages" not in run.item


@pytest.mark.parametrize(
    ("limit", "texts", "extent"),
    [
        ("3", ["Gar"], "shortened to the first 3 of 12 characters, up to page 1"),
        ("6", ["Garten"], "shortened to the first 6 of 12 characters, up to page 1"),
        (
            "7",
            ["Garten", "", "K"],
            "shortened to the first 7 of 12 characters, up to page 3",
        ),
        ("12", ["Garten", "", "Keller", ""], "12 characters"),
    ],
)
def test_a_limit_counts_over_the_pages_and_leaves_out_the_rest(
    pngx: Pngx, store: Store, limit: str, texts: list[str], extent: str
) -> None:
    store(pdf_of("Garten", "", "Keller", ""))

    run = pngx(*_BY_PAGE, "--max-chars", limit, "--json")
    shown = pngx(*_BY_PAGE, "--max-chars", limit).stdout

    assert [page["text"] for page in run.item["pages"]] == texts
    assert run.item["text_length"] == 12
    assert run.item["text_shortened"] is (len(texts) < 4)
    assert "Pages without text: 2, 4." in _only_warning(run)[1]
    assert f"\n\nText by page from the PDF, {extent}:\nPage 1:\n" in shown


@pytest.mark.parametrize(
    ("flags", "named"),
    [
        (("--by-page",), "--by-page needs --text"),
        (("--text", "--pages", "3"), "--pages needs --by-page"),
        (("--pages", "3"), "--pages needs --by-page"),
        (
            ("--text", "--by-page", "--sparse-text-limit", "0"),
            "--sparse-text-limit does not go with --by-page",
        ),
        (("--text", "--by-page", "--pages", "3-"), "3-5"),
        (("--text", "--by-page", "--pages", "1,3"), "3-5"),
        (("--text", "--by-page", "--pages", "last"), "3-5"),
        (("--text", "--by-page", "--pages", ""), "3-5"),
    ],
)
def test_flags_without_a_meaning_are_a_usage_error(
    pngx: Pngx, paperless: StubPaperless, flags: tuple[str, ...], named: str
) -> None:
    run = pngx("show", "1423", *flags, "--json")

    assert run.exit_code == 2
    assert run.envelope["error"]["code"] == "usage"
    assert named in run.envelope["error"]["message"]
    assert paperless.requests == []


def _unreadable(run: FinishedRun) -> dict[str, Any]:
    error: dict[str, Any] = run.envelope["error"]
    assert (run.exit_code, error["code"]) == (22, "unreadable_pdf")
    assert error["retry"] is False
    assert run.item["id"] == 1423
    assert "pages" not in run.item
    return error


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        (b"\x89PNG", "no PDF"),
        (pdf_of("Garten")[:200], "damaged"),
        (_CLOSED.read_bytes(), "password"),
        (pdf_with(page_with("Garten"), UNREADABLE_PAGE), "page 2"),
    ],
    ids=["image", "cut-off", "password", "one-page"],
)
def test_a_file_that_cannot_be_read_by_page_keeps_the_metadata(
    pngx: Pngx, store: Store, raw: bytes, reason: str
) -> None:
    store(raw)

    message = _unreadable(pngx(*_BY_PAGE, "--json"))["message"]

    assert reason in message
    assert "`pngx download 1423`" in message


def test_a_file_that_takes_longer_than_a_minute_is_given_up(
    pngx: Pngx, monkeypatch: pytest.MonkeyPatch
) -> None:
    defaults = read_pages.__kwdefaults__
    assert defaults is not None
    assert defaults["limits"] == ReadLimits(seconds=60)
    monkeypatch.setitem(defaults, "limits", ReadLimits(seconds=0))

    error = _unreadable(pngx(*_BY_PAGE, "--json"))

    assert "longer than 0 seconds" in error["message"]


# It starts a process, which takes long on a loaded machine.
@pytest.mark.timeout(30)
@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no SIGINT to send")
def test_ctrl_c_ends_a_read_that_would_take_minutes(
    paperless: StubPaperless, store: Store
) -> None:
    store(pdf_with_slow_fonts())
    file_wanted = threading.Event()

    def watch(seen: StubRoute) -> None:
        if seen.path == DOWNLOAD:
            file_wanted.set()

    paperless.on_request = watch
    with subprocess.Popen(
        [sys.executable, "-m", "pngx_sdk", *_BY_PAGE],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    ) as reading:
        assert file_wanted.wait(timeout=20)
        # Nothing tells when the read starts. A second is enough to get there.
        time.sleep(1)
        reading.send_signal(signal.SIGINT)
        try:
            stdout, stderr = reading.communicate(timeout=5)
        finally:
            reading.kill()

    assert reading.returncode == 130
    assert "Heating advance" in stdout
    assert "interrupted" in stderr
    assert "Traceback" not in stderr


def test_sparse_text_points_to_the_text_by_page(
    pngx: Pngx, paperless: StubPaperless
) -> None:
    paperless.answer(DOCUMENT, full_document(content="Garten", page_count=3))

    code, message = _only_warning(pngx("show", "1423", "--text", "--json"))

    assert code == "sparse_text"
    assert "`pngx show 1423 --text --by-page`" in message
