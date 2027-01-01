"""Answers in the form of Paperless-ngx 3.6.3, with invented data."""

from typing import Any
from urllib.parse import quote

DOCUMENTS = "/api/documents/"
CORRESPONDENTS = "/api/correspondents/"
CUSTOM_FIELDS = "/api/custom_fields/"
DOCUMENT_TYPES = "/api/document_types/"
TAGS = "/api/tags/"
DOCUMENT = f"{DOCUMENTS}1423/"
BULK_EDIT = f"{DOCUMENTS}bulk_edit/"
DOWNLOAD = f"{DOCUMENT}download/"
UPLOAD = f"{DOCUMENTS}post_document/"
TASKS = "/api/tasks/"

# What the server says to an upload request without a file.
NO_FILE = {"document": ["No file was submitted."]}

FULL_TEXT = "Dear tenant, this text must stay on the server."


def listing(
    *entries: dict[str, Any], count: int | None = None, next_link: str | None = None
) -> dict[str, Any]:
    """One page of a list. ``count`` defaults to what the page holds."""
    return {
        "count": len(entries) if count is None else count,
        "next": next_link,
        "previous": None,
        "results": list(entries),
    }


def document(document_id: int = 1423, **changes: Any) -> dict[str, Any]:
    """A document as a list shows it, full text included."""
    return {
        "id": document_id,
        "title": "Heating advance",
        "content": FULL_TEXT,
        "created": "2026-11-03",
        "correspondent": None,
        "tags": [],
        "custom_fields": [],
        **changes,
    }


def full_document(**changes: Any) -> dict[str, Any]:
    """Document 1423 on its own, with every key that was asked for but the text."""
    return {
        "id": 1423,
        "title": "Heating advance",
        "created": "2026-11-03",
        "correspondent": None,
        "document_type": None,
        "tags": [],
        "archive_serial_number": None,
        "page_count": 1,
        "added": "2026-11-04T09:12:31.250000Z",
        "modified": "2026-11-05T10:00:00Z",
        "original_file_name": "scan.pdf",
        "archived_file_name": None,
        "custom_fields": [],
        **changes,
    }


def editable(document_id: int, **changes: Any) -> dict[str, Any]:
    """What a change needs to know of a document, and the right to change it."""
    return {
        "id": document_id,
        "title": f"Letter {document_id}",
        "created": "2026-11-03",
        "correspondent": None,
        "document_type": None,
        "tags": [],
        "custom_fields": [],
        "user_can_change": True,
        **changes,
    }


def description(*actions: str) -> dict[str, Any]:
    """How the server describes a document to a token that may do ``actions``."""
    offered: dict[str, Any] = (
        {"actions": {action: {} for action in actions}} if actions else {}
    )
    return {"name": "Document", "renders": ["application/json"], **offered}


def task(status: str, result: dict[str, Any] | None = None) -> dict[str, Any]:
    """An upload as the list of tasks shows it."""
    return {
        "id": 5,
        "task_id": "a1b2",
        "task_type": "consume_file",
        "status": status,
        "input_data": {"filename": "bill.pdf", "mime_type": "application/pdf"},
        "result_data": result,
        "related_document_ids": [],
    }


def failed_task(message: str, error_type: str = "ConsumerError") -> dict[str, Any]:
    """A task whose file the server could not process."""
    result = {
        "error_type": error_type,
        "error_message": message,
        "traceback": 'File "/usr/src/paperless/src/documents/consumer.py", line 252',
    }
    return task("failure", result)


def added(document_id: int, **changes: Any) -> dict[str, Any]:
    """A document as it is read after its upload."""
    return {**editable(document_id), "duplicate_documents": [], **changes}


def file_headers(name: str) -> dict[str, str]:
    """The headers of a file. Only the second name in them is complete."""
    ascii_name = name.encode("ascii", "ignore").decode("ascii")
    plain = "".join(filter(str.isprintable, ascii_name))
    return {
        "Content-Type": "application/pdf",
        "Content-Disposition": (
            f'attachment; filename="{plain}"; '
            f"filename*=utf-8''{quote(name, safe='')}"
        ),
    }


def hit(highlights: str) -> dict[str, Any]:
    """What a search by text adds to a document."""
    return {"score": 2.5, "highlights": highlights, "note_highlights": None, "rank": 1}


def entry(entry_id: int, name: str, **more: Any) -> dict[str, Any]:
    """A tag, a correspondent or a document type. A tag can have a ``parent``."""
    return {
        "id": entry_id,
        "name": name,
        "slug": "ignored",
        "document_count": 1,
        **more,
    }


def custom_field(
    entry_id: int, name: str, data_type: str = "string", **options: str
) -> dict[str, Any]:
    """A custom field, a select field when it has options as ``id=label``."""
    choices = [{"id": each, "label": label} for each, label in options.items()]
    return {
        "id": entry_id,
        "name": name,
        "data_type": "select" if choices else data_type,
        "extra_data": {"select_options": choices} if choices else None,
    }
