"""What ``--query`` finds, on a server in English and on one in German."""

import pytest

from pngx_sdk._backend._connection import Connection
from tests.e2e._archive import Archive
from tests.e2e._json_run import run_json

# Each test may wait for a container of its own.
pytestmark = [pytest.mark.e2e, pytest.mark.timeout(300)]


@pytest.mark.parametrize(
    ("server", "finds"),
    [
        ("paperless", {"Rechnung": False, "invoice": True}),
        ("german_paperless", {"Rechnung": True}),
    ],
    ids=["english", "german"],
)
def test_a_query_finds_other_forms_of_a_word_in_the_language_of_the_server(
    request: pytest.FixtureRequest, server: str, finds: dict[str, bool]
) -> None:
    connection: Connection = request.getfixturevalue(server)
    letter = Archive(connection).upload(
        "Zwei Rechnungen anbei. Two invoices enclosed.", title="Anlage"
    )

    def is_found(*words: str) -> bool:
        found = run_json(connection, "search", *words)
        return letter in [item["id"] for item in found["items"]]

    assert {word: is_found("--query", word) for word in finds} == finds
    assert is_found("--query", "Rechnungen")
    assert is_found("Rechnung")
