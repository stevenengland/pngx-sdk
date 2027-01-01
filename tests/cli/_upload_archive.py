"""A stub server that takes one upload and stores it as document 31."""

from tests.backend import _canned_answers as canned
from tests.backend._stub_server import StubPaperless

NEW_DOCUMENT = f"{canned.DOCUMENTS}31/"


def take_uploads(paperless: StubPaperless) -> None:
    """Give an empty archive with some master data. The task is a1b2."""
    paperless.answer(canned.DOCUMENTS, canned.listing())
    paperless.answer(canned.TASKS, canned.listing())
    paperless.answer(canned.UPLOAD, "a1b2", method="POST")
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
