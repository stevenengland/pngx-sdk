"""A stub server that takes one upload and stores it as document 31."""

from collections.abc import Callable

from tests.backend import _canned_answers as canned
from tests.backend._stub_server import NO_ANSWER, StubPaperless

NEW_DOCUMENT = f"{canned.DOCUMENTS}31/"


def take_uploads(paperless: StubPaperless) -> None:
    """Give an empty archive with some master data. The task is a1b2."""
    paperless.answer(canned.DOCUMENTS, canned.listing())
    paperless.answer(canned.TASKS, canned.listing())
    paperless.answer(canned.UPLOAD, "a1b2", method="POST")
    paperless.answer(
        canned.UPLOAD, canned.NO_FILE, method="POST", status=400, bare=True
    )
    paperless.answer(
        canned.TASKS,
        canned.listing(canned.task("success", {"document_id": 31})),
        query={"task_id": "a1b2"},
    )
    paperless.answer(NEW_DOCUMENT, canned.added(31, title="bill"))
    paperless.answer(
        canned.CORRESPONDENTS, canned.listing(canned.entry(12, "Stadtwerke"))
    )
    paperless.answer(canned.DOCUMENT_TYPES, canned.listing(canned.entry(4, "Invoice")))
    paperless.answer(
        canned.TAGS,
        canned.listing(
            canned.entry(2, "Home"),
            canned.entry(3, "Flat", parent=2),
            canned.entry(9, "Inbox"),
        ),
    )
    paperless.answer(
        canned.CUSTOM_FIELDS,
        canned.listing(
            canned.custom_field(1, "Reference"),
            canned.custom_field(2, "Sum", "monetary"),
            canned.custom_field(3, "Related", "documentlink"),
        ),
    )


def lose_the_answer(
    paperless: StubPaperless, also: Callable[[], None] | None = None
) -> None:
    """Hang up once the file has arrived, and not when a right is asked for."""

    def hang_up() -> None:
        if paperless.forms_for(canned.UPLOAD):
            paperless.answer(canned.UPLOAD, b"", method="POST", status=NO_ANSWER)
            if also:
                also()

    paperless.on_change = hang_up
