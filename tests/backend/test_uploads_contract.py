"""What every backend must do to add a file and to follow its task."""

import io
import json
import traceback
from collections.abc import Awaitable, Callable
from datetime import date
from typing import Any

import pytest

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._document_copy import DocumentCopy
from pngx_sdk._backend._error_kind import ErrorKind
from pngx_sdk._backend._new_document import NewDocument
from pngx_sdk._backend._port import Backend
from pngx_sdk._backend._task_state import TaskState
from pngx_sdk._backend._upload_task import UploadTask
from tests.backend._canned_answers import (
    DOCUMENT,
    DOCUMENTS,
    TASKS,
    UPLOAD,
    added,
    failed_task,
    listing,
    task,
)
from tests.backend._with_backend import TOKEN, with_backend
from tests.backend._stub_server import NO_ANSWER, StubPaperless

_RAW = b"%PDF-1.7\r\n\r\n--invented\r\n"
_BY_CHECKSUM = {"checksum__iexact": "ab12", "fields": "id,title", "ordering": "id"}


class _WatchedFile(io.BytesIO):
    """A file that notes how much is read at once."""

    def __init__(self, raw: bytes) -> None:
        super().__init__(raw)
        self.portions: list[int] = []

    def read(self, size: int | None = -1, /) -> bytes:
        portion = super().read(size)
        self.portions.append(len(portion))
        return portion


async def _send(stub: StubPaperless, new: NewDocument, raw: bytes = _RAW) -> str:
    return await with_backend(
        stub, lambda backend: backend.uploads.send(new, io.BytesIO(raw))
    )


@pytest.mark.asyncio
async def test_the_file_goes_out_with_everything_that_was_asked_for(
    paperless: StubPaperless,
) -> None:
    paperless.answer(UPLOAD, "a1b2", method="POST")
    new = NewDocument(
        file_name="Müller Rechnung.pdf",
        title="Wärme 2026",
        created=date(2026, 12, 31),
        correspondent=12,
        document_type=4,
        tags=[3, 8],
        fields={1: "R-1=2", 2: True, 3: None},
    )

    task_id = await _send(paperless, new)

    assert task_id == "a1b2"
    form = paperless.forms_for(UPLOAD)[0]
    assert (form.file_name, form.raw) == ("Müller Rechnung.pdf", _RAW)
    fields = json.loads(form.values.pop("custom_fields")[0])
    assert fields == {"1": "R-1=2", "2": True, "3": None}
    assert form.values == {
        "title": ["Wärme 2026"],
        "created": ["2026-12-31"],
        "correspondent": ["12"],
        "document_type": ["4"],
        "tags": ["3", "8"],
    }


@pytest.mark.asyncio
async def test_nothing_is_sent_for_what_nobody_asked_for(
    paperless: StubPaperless,
) -> None:
    paperless.answer(UPLOAD, "a1b2", method="POST")

    await _send(paperless, NewDocument("bill.pdf"))

    assert paperless.forms_for(UPLOAD)[0].values == {}


@pytest.mark.asyncio
async def test_a_title_is_no_template(paperless: StubPaperless) -> None:
    """The server fills in what stands in double braces."""
    paperless.answer(UPLOAD, "a1b2", method="POST")

    await _send(paperless, NewDocument("bill.pdf", title="{{ added_year }} {% if"))

    assert paperless.forms_for(UPLOAD)[0].values["title"] == [
        "{{ '{' }}{{ '{' }} added_year }} {{ '{' }}% if"
    ]


@pytest.mark.asyncio
async def test_a_large_file_is_read_in_portions(paperless: StubPaperless) -> None:
    paperless.answer(UPLOAD, "a1b2", method="POST")
    raw = _WatchedFile(b"x" * 5_000_000)

    await with_backend(
        paperless, lambda backend: backend.uploads.send(NewDocument("big.pdf"), raw)
    )

    assert len(paperless.forms_for(UPLOAD)[0].raw) == 5_000_000
    assert 0 < max(raw.portions) <= 1_000_000


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "body", "kind", "may_have_written"),
    [
        (400, {"tags": ["Unknown."]}, ErrorKind.INVALID_REQUEST, False),
        (400, b"<html>", ErrorKind.INVALID_REQUEST, False),
        (401, {"detail": "Invalid token."}, ErrorKind.UNAUTHENTICATED, False),
        (403, b"Insufficient permissions", ErrorKind.FORBIDDEN, False),
        (302, {}, ErrorKind.UNEXPECTED_RESPONSE, False),
        (413, b"<html>", ErrorKind.INVALID_REQUEST, False),
        (500, b"<html>", ErrorKind.SERVER_ERROR, True),
        (200, b"<html>", ErrorKind.UNEXPECTED_RESPONSE, True),
        (NO_ANSWER, b"", ErrorKind.UNREACHABLE, True),
    ],
)
async def test_a_failure_tells_whether_the_file_may_have_arrived(
    paperless: StubPaperless,
    status: int,
    body: Any,
    kind: ErrorKind,
    may_have_written: bool,
) -> None:
    paperless.answer(UPLOAD, body, method="POST", status=status)

    with pytest.raises(BackendError) as caught:
        await _send(paperless, NewDocument("bill.pdf"))

    error = caught.value
    assert (error.kind, error.may_have_written) == (kind, may_have_written)
    assert len(paperless.forms_for(UPLOAD)) == 1
    assert TOKEN not in "".join(traceback.format_exception(error))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "task_id", ["", "a1b2\n\x1b[2J", "a1b2\u202e", "a1b2; rm x", "a" * 73]
)
async def test_an_answer_that_is_no_task_id_leaves_the_file_unconfirmed(
    paperless: StubPaperless, task_id: str
) -> None:
    """The id is printed, and offered as part of a command to run."""
    paperless.answer(UPLOAD, task_id, method="POST")

    with pytest.raises(BackendError) as caught:
        await _send(paperless, NewDocument("bill.pdf"))

    error = caught.value
    assert (error.kind, error.may_have_written) == (
        ErrorKind.UNEXPECTED_RESPONSE,
        True,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "body", "words"),
    [
        (400, {"document": ["File type a/b not supported"]}, "File type a/b"),
        (413, b"<html>", "of this size"),
    ],
)
async def test_a_refused_file_has_the_reason_of_the_server(
    paperless: StubPaperless, status: int, body: object, words: str
) -> None:
    paperless.answer(UPLOAD, body, method="POST", status=status)

    with pytest.raises(BackendError, match=words):
        await _send(paperless, NewDocument("bill.pdf"))


@pytest.mark.asyncio
async def test_copies_are_found_by_their_checksum(paperless: StubPaperless) -> None:
    paperless.answer(DOCUMENTS, listing({"id": 7, "title": "Bill"}))

    copies = await with_backend(
        paperless, lambda backend: backend.uploads.find_copies("ab12")
    )

    assert list(copies) == [DocumentCopy(7, "Bill")]
    assert paperless.queries_for(DOCUMENTS) == [
        {**_BY_CHECKSUM, "page": "1", "page_size": "1000"}
    ]


@pytest.mark.asyncio
async def test_copies_on_later_pages_are_found_by_page_number(
    paperless: StubPaperless,
) -> None:
    """The link to the next page is never requested."""
    elsewhere = "https://elsewhere.example.com/api/documents/?page=2"
    first = listing({"id": 7, "title": "Bill"}, count=2, next_link=elsewhere)
    paperless.answer(DOCUMENTS, first, query={"page": "1"})
    second = listing({"id": 8, "title": "Again"}, count=2)
    paperless.answer(DOCUMENTS, second, query={"page": "2"})

    copies = await with_backend(
        paperless, lambda backend: backend.uploads.find_copies("ab12")
    )

    assert list(copies) == [DocumentCopy(7, "Bill"), DocumentCopy(8, "Again")]
    assert paperless.queries_for(DOCUMENTS) == [
        {**_BY_CHECKSUM, "page": page, "page_size": "1000"} for page in ("1", "2")
    ]


_TRACED = failed_task("bill.pdf: InputFileError: ")
_SCRIPT = failed_task("Error while executing post-consume script: no")
_WORKER = failed_task("Worker exited prematurely.", "WorkerLostError")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        (task("pending"), {"state": TaskState.RUNNING}),
        (task("started"), {"state": TaskState.RUNNING}),
        (
            task("success", {"document_id": 7}),
            {"state": TaskState.STORED, "document_id": 7},
        ),
        (
            task("failure", {"duplicate_of": 7, "duplicate_in_trash": False}),
            {"state": TaskState.DUPLICATE, "document_id": 7},
        ),
        (
            task("failure", {"duplicate_of": 7, "duplicate_in_trash": True}),
            {"state": TaskState.DUPLICATE, "document_id": 7, "in_trash": True},
        ),
        (
            _TRACED,
            {"state": TaskState.FAILED, "reason": "bill.pdf: InputFileError:"},
        ),
        (
            _SCRIPT,
            {
                "state": TaskState.FAILED,
                "reason": "Error while executing post-consume script: no",
                "may_have_stored": True,
            },
        ),
        (
            _WORKER,
            {
                "state": TaskState.FAILED,
                "reason": "Worker exited prematurely.",
                "may_have_stored": True,
            },
        ),
        (
            task("revoked", {"reason": "Task terminated during execution."}),
            {
                "state": TaskState.FAILED,
                "reason": "Task terminated during execution.",
                "may_have_stored": True,
            },
        ),
        (task("failure"), {"state": TaskState.FAILED, "may_have_stored": True}),
        (
            task("success", {"reason": "Barcode splitting complete!"}),
            {
                "state": TaskState.WITHOUT_DOCUMENT,
                "reason": "Barcode splitting complete!",
            },
        ),
    ],
)
async def test_every_end_of_a_task_is_told_apart(
    paperless: StubPaperless, answer: dict[str, Any], expected: dict[str, Any]
) -> None:
    paperless.answer(TASKS, listing(answer))

    found = await with_backend(paperless, lambda backend: backend.uploads.task("a1b2"))

    assert found == UploadTask(file_name="bill.pdf", **expected)
    assert paperless.queries_for(TASKS) == [
        {"task_id": "a1b2", "task_type": "consume_file"}
    ]


@pytest.mark.asyncio
async def test_an_unknown_task_is_none(paperless: StubPaperless) -> None:
    paperless.answer(TASKS, listing())

    assert (
        await with_backend(paperless, lambda backend: backend.uploads.task("a1b2"))
        is None
    )


@pytest.mark.asyncio
async def test_a_new_document_comes_with_its_copies_and_without_its_text(
    paperless: StubPaperless,
) -> None:
    copies = [
        {"id": 7, "title": "Bill", "deleted_at": None},
        {"id": 8, "title": "Old", "deleted_at": "2026-12-31T18:51:14.269583Z"},
    ]
    paperless.answer(DOCUMENT, added(1423, tags=[3], duplicate_documents=copies))

    found = await with_backend(paperless, lambda backend: backend.uploads.added(1423))

    assert (found.state.id, found.state.tags) == (1423, frozenset({3}))
    assert list(found.copies) == [
        DocumentCopy(7, "Bill"),
        DocumentCopy(8, "Old", in_trash=True),
    ]
    assert "content" not in paperless.queries_for(DOCUMENT)[0]["fields"].split(",")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("path", "method", "words"),
    [(TASKS, "GET", "read tasks"), (UPLOAD, "POST", "add documents")],
)
async def test_a_missing_right_is_named_and_nothing_is_sent(
    paperless: StubPaperless, path: str, method: str, words: str
) -> None:
    paperless.answer(TASKS, listing())
    paperless.answer(path, {"detail": "No."}, method=method, status=403)

    with pytest.raises(BackendError, match=words) as caught:
        await with_backend(paperless, lambda backend: backend.uploads.check_rights())

    assert caught.value.kind is ErrorKind.FORBIDDEN
    assert paperless.forms_for(UPLOAD) == []


@pytest.mark.asyncio
async def test_the_question_for_the_rights_carries_no_file_and_no_metadata(
    paperless: StubPaperless,
) -> None:
    """A dry run asks it. The server refuses the request, so nothing is stored."""
    paperless.answer(TASKS, listing())
    paperless.answer(UPLOAD, {"document": ["No file."]}, method="POST", status=400)

    await with_backend(paperless, lambda backend: backend.uploads.check_rights())

    asked = [seen for seen in paperless.requests if seen.path in {TASKS, UPLOAD}]
    assert [(seen.method, seen.path, seen.query, seen.sent) for seen in asked] == [
        ("GET", TASKS, {}, b""),
        ("POST", UPLOAD, {}, b""),
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("path", "ask"),
    [
        (TASKS, lambda backend: backend.uploads.check_rights()),
        (TASKS, lambda backend: backend.uploads.task("a1b2")),
        (DOCUMENTS, lambda backend: backend.uploads.find_copies("ab12")),
        (DOCUMENT, lambda backend: backend.uploads.added(1423)),
    ],
    ids=["rights", "task", "copies", "added"],
)
@pytest.mark.parametrize(
    ("status", "body", "kind"),
    [
        (401, {"detail": "Invalid token."}, ErrorKind.UNAUTHENTICATED),
        (403, {"detail": "No permission."}, ErrorKind.FORBIDDEN),
        (500, b"<html>", ErrorKind.SERVER_ERROR),
        (200, b"<html>", ErrorKind.UNEXPECTED_RESPONSE),
        (NO_ANSWER, b"", ErrorKind.UNREACHABLE),
    ],
)
async def test_a_failed_question_has_a_kind_and_shows_no_token(
    paperless: StubPaperless,
    path: str,
    ask: Callable[[Backend], Awaitable[object]],
    status: int,
    body: object,
    kind: ErrorKind,
) -> None:
    paperless.answer(path, body, status=status)

    with pytest.raises(BackendError) as caught:
        await with_backend(paperless, ask)

    assert caught.value.kind is kind
    assert TOKEN not in "".join(traceback.format_exception(caught.value))
