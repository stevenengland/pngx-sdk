"""What every backend must make of the question for the right to add documents."""

import traceback

import pytest

from pngx_sdk._backend._backend_error import BackendError
from pngx_sdk._backend._error_kind import ErrorKind
from tests.backend._canned_answers import NO_FILE, TASKS, UPLOAD, listing
from tests.backend._stub_server import NO_ANSWER, StubPaperless
from tests.backend._with_backend import TOKEN, with_backend


@pytest.mark.asyncio
async def test_the_words_of_the_refusal_do_not_matter(
    paperless: StubPaperless,
) -> None:
    """The server words it in the language of the request."""
    paperless.answer(TASKS, listing())
    refusal = {"document": ["Es wurde keine Datei übermittelt."]}
    paperless.answer(UPLOAD, refusal, method="POST", status=400)

    await with_backend(paperless, lambda backend: backend.uploads.check_rights())


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "body", "kind"),
    [
        (200, b"<html>Sign in</html>", ErrorKind.UNEXPECTED_RESPONSE),
        (200, NO_FILE, ErrorKind.UNEXPECTED_RESPONSE),
        (302, {}, ErrorKind.UNEXPECTED_RESPONSE),
        (400, b"<html>", ErrorKind.UNEXPECTED_RESPONSE),
        (400, {"detail": "Bad request."}, ErrorKind.UNEXPECTED_RESPONSE),
        (404, {"detail": "Not found."}, ErrorKind.UNEXPECTED_RESPONSE),
        (406, {"detail": "Invalid version."}, ErrorKind.INCOMPATIBLE_SERVER),
        (503, b"<html>", ErrorKind.SERVER_ERROR),
        (NO_ANSWER, b"", ErrorKind.UNREACHABLE),
    ],
)
async def test_only_the_refusal_of_a_missing_file_shows_the_right(
    paperless: StubPaperless, status: int, body: object, kind: ErrorKind
) -> None:
    paperless.answer(TASKS, listing())
    paperless.answer(UPLOAD, body, method="POST", status=status)

    with pytest.raises(BackendError) as caught:
        await with_backend(paperless, lambda backend: backend.uploads.check_rights())

    assert (caught.value.kind, caught.value.may_have_written) == (kind, False)
    assert TOKEN not in "".join(traceback.format_exception(caught.value))
