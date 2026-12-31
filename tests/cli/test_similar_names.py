"""Which names stop ``create``, one invented example per line."""

from collections.abc import Callable

import pytest

from tests.backend._canned_answers import CORRESPONDENTS, entry, listing
from tests.backend._stub_server import StubPaperless
from tests.cli._finished_run import FinishedRun

Pngx = Callable[..., FinishedRun]


@pytest.fixture(autouse=True)
def login(paperless: StubPaperless, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PNGX_URL", paperless.url)
    monkeypatch.setenv("PNGX_TOKEN", "stub-credential")


_SIMILAR = [
    ("Stadtwerke", "stadtwerke"),
    ("Stadtwerke", "Stadt Werke"),
    ("Stadtwerke", "Stadt-Werke"),
    ("M\u00fcller", "Mueller"),
    ("M\u00fcller", "Mu\u0308ller"),
    ("Stra\u00dfenbau", "Strassenbau"),
    ("\u00c4RZTEKAMMER", "Aerztekammer"),
    ("Stadtwerke", "Stadtwerke GmbH"),
    ("Muster GmbH & Co. KG", "Muster AG"),
    ("Sportverein", "Sportverein e.V."),
    ("Sportverein eV", "Sportverein e. V."),
    ("Muster e.V. S\u00fcd", "Muster S\u00fcd"),
    ("AG", "ag"),
    ("Example Ltd", "Example Limited"),
    ("Muster UG (haftungsbeschr\u00e4nkt)", "Muster"),
    ("Stadtwerke", "Stadtwerke Musterstadt"),
    ("Praxis Dr. Muster", "Dr. Muster"),
    ("Tax", "Tax 2026"),
    ("Versicherung", "Verischerung"),
    ("Versicherung", "Versicherungen"),
    ("Invoice", "Invoices"),
    ("Invoice", "Invocie"),
    ("Meier", "Maier"),
    ("Stadtwerke", "Stadwerken"),
    ("Stadtwerke Musterstadt", "Stadwerke Musterstadt"),
]
_DIFFERENT = [
    ("Tax 2026", "Tax 2027"),
    ("Contract 12", "Contract 21"),
    ("Contract 10001", "Contract 10002"),
    ("Account 1", "Account 11"),
    ("Account A", "Account B"),
    ("House II", "House III"),
    ("Bank", "Bahn"),
    ("Rent", "Rest"),
    ("Newspaper", "Newpapers"),
    ("Haus", "Hausrat"),
    ("Haus", "Krankenhaus"),
    ("Deutsche Bank", "Deutsche Bahn"),
    ("Muster GmbH", "Beispiel GmbH"),
    ("AG", "KG"),
    ("Stadtwerke Musterstadt", "Stadtwerke Beispielheim"),
    ("Contract", "Contact lens"),
]


@pytest.mark.parametrize(
    ("existing", "wanted", "exit_code"),
    [
        *((one, other, 17) for one, other in _SIMILAR),
        *((other, one, 17) for one, other in _SIMILAR),
        *((one, other, 0) for one, other in _DIFFERENT),
        *((other, one, 0) for one, other in _DIFFERENT),
    ],
)
def test_a_similar_name_stops_and_another_one_does_not(
    pngx: Pngx, paperless: StubPaperless, existing: str, wanted: str, exit_code: int
) -> None:
    paperless.answer(CORRESPONDENTS, listing(entry(12, existing)))

    assert pngx("correspondents", "create", wanted).exit_code == exit_code
