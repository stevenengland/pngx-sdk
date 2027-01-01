"""``upload`` as a user starts it, against real servers."""

import pathlib
import uuid
from collections.abc import Callable

import pytest

from pngx_sdk._backend._connection import Connection
from tests.e2e._archive import Archive
from tests.e2e._json_run import run_json

# The first test of the tier waits for the containers.
pytestmark = [pytest.mark.e2e, pytest.mark.timeout(300)]

NewFile = Callable[..., str]


@pytest.fixture
def new_file(tmp_path: pathlib.Path) -> NewFile:
    """Write a file that no archive has yet and return its path."""

    def write(name: str, start: str = "Invented letter") -> str:
        path = tmp_path / name
        path.write_text(f"{start} {uuid.uuid4().hex}\n", encoding="utf-8")
        return str(path)

    return write


def test_a_file_with_metadata_becomes_a_document(
    paperless: Connection, new_file: NewFile
) -> None:
    archive = Archive(paperless)
    above = archive.create("tags", name="Upload root")["id"]
    archive.create("tags", name="Upload leaf", parent=above)
    archive.create("correspondents", name="Upload sender")
    archive.create("document_types", name="Upload type")
    archive.create("custom_fields", name="Upload sum", data_type="monetary")
    archive.create("custom_fields", name="Upload note", data_type="longtext")
    upload = (
        *("upload", new_file("Übergröße & Söhne.txt")),
        *("--title", "Wärme {{ added_year }} {% raw", "--created", "2026-12-01"),
        *("--correspondent", "upload sender", "--document-type", "Upload type"),
        *("--tag", "Upload leaf", "--set-field", "Upload sum=EUR12.5"),
        *("--set-field", "Upload note="),
    )

    planned = run_json(paperless, *upload)
    done = run_json(paperless, *upload, "--apply")

    assert (planned["exit_code"], planned["applied"]) == (0, False)
    assert (done["exit_code"], done["applied"]) == (0, True)
    item = done["items"][0]
    assert item["outcome"] == "created"
    assert item["changes"] == planned["items"][0]["changes"]
    shown = run_json(paperless, "show", str(item["id"]))["items"][0]
    assert shown["title"] == "Wärme {{ added_year }} {% raw"
    assert shown["original_file_name"] == "Übergröße & Söhne.txt"
    assert shown["fields"] == {"Upload sum": "EUR12.50", "Upload note": None}
    assert {tag["name"] for tag in shown["tags"]} == {"Upload root", "Upload leaf"}


def test_a_second_copy_needs_permission_and_gives_a_warning(
    paperless: Connection, new_file: NewFile
) -> None:
    path = new_file("twice.txt")

    first = run_json(paperless, "upload", path, "--apply")
    stopped = run_json(paperless, "upload", path, "--apply")
    second = run_json(paperless, "upload", path, "--allow-duplicate", "--apply")

    first_id = first["items"][0]["id"]
    assert (stopped["exit_code"], stopped["applied"]) == (16, False)
    assert stopped["error"]["existing"] == {"id": first_id, "name": "twice"}
    assert second["exit_code"] == 0
    assert second["items"][0]["id"] != first_id
    assert [warning["code"] for warning in second["warnings"]] == ["duplicate_stored"]
    assert f"document {first_id} 'twice'" in second["warnings"][0]["message"]


def test_a_server_that_refuses_second_copies_names_the_first(
    other_paperless: Connection, new_file: NewFile
) -> None:
    path = new_file("strict.txt")
    again = ("upload", path, "--allow-duplicate", "--apply")

    first = run_json(other_paperless, "upload", path, "--apply")
    refused = run_json(other_paperless, *again)
    first_id = first["items"][0]["id"]
    Archive(other_paperless).trash(first_id)
    trashed = run_json(other_paperless, *again)

    assert (refused["exit_code"], refused["applied"]) == (16, False)
    assert refused["error"]["code"] == "already_exists"
    assert refused["error"]["existing"]["id"] == first_id
    assert trashed["exit_code"] == 16
    hint = "A document with this file is in the trash."
    assert hint in trashed["error"]["message"]


def test_a_broken_file_gives_the_reason_without_a_traceback(
    paperless: Connection, new_file: NewFile
) -> None:
    path = new_file("broken.pdf", start="%PDF-1.4\nno pages")

    run = run_json(paperless, "upload", path, "--apply")

    assert (run["exit_code"], run["applied"]) == (19, False)
    assert "broken.pdf" in run["error"]["message"]
    assert "Traceback" not in run["error"]["message"]
    assert "/usr/" not in run["error"]["message"]


def test_the_waiting_can_be_taken_up_later(
    paperless: Connection, new_file: NewFile
) -> None:
    path = new_file("later.txt")

    sent = run_json(paperless, "upload", path, "--apply", "--wait", "0")
    task = sent["items"][0]["task"]
    followed = run_json(paperless, "upload", "--follow", task)
    unknown = run_json(paperless, "upload", "--follow", "no-such-task")

    # A quick server can be done before the only question.
    assert sent["exit_code"] in {0, 18}
    assert followed["exit_code"] == 0
    assert followed["items"][0]["outcome"] == "created"
    assert followed["items"][0]["file"] == "later.txt"
    assert unknown["exit_code"] == 3


@pytest.mark.parametrize(
    ("permissions", "words"),
    [
        (("view_document", "add_document"), "may not read tasks"),
        (("view_document", "view_paperlesstask"), "may not add documents"),
    ],
)
def test_a_missing_right_shows_in_the_dry_run(
    paperless: Connection,
    new_file: NewFile,
    permissions: tuple[str, ...],
    words: str,
) -> None:
    colleague = Archive(paperless).colleague(*permissions)[1]

    run = run_json(colleague, "upload", new_file("refused.txt"))

    assert run["exit_code"] == 13
    assert words in run["error"]["message"]
