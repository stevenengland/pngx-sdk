"""The package metadata declares its licence once and bounds what it depends on."""

import re
import tomllib
from pathlib import Path

import pytest
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.version import Version

REPO_ROOT = Path(__file__).resolve().parents[2]
PYPROJECT = REPO_ROOT / "pyproject.toml"
CONSTRAINTS = REPO_ROOT / "requirements" / "constraints.txt"


def _classifiers() -> list[str]:
    with PYPROJECT.open("rb") as handle:
        return list(tomllib.load(handle)["project"]["classifiers"])


def _project_table() -> dict[str, object]:
    with PYPROJECT.open("rb") as handle:
        return dict(tomllib.load(handle)["project"])


def test_the_license_is_declared_as_an_spdx_expression() -> None:
    # given / when
    project = _project_table()

    # then
    assert project["license"] == "MIT"
    assert project["license-files"] == ["LICENSE"]


def test_no_license_classifier_restates_the_spdx_expression() -> None:
    # given / when
    classifiers = _classifiers()

    # then
    assert [entry for entry in classifiers if entry.startswith("License ::")] == []


def _runtime_requirements() -> list[Requirement]:
    dependencies = _project_table()["dependencies"]
    assert isinstance(dependencies, list)
    return [Requirement(entry) for entry in dependencies]


def _locked(name: str) -> Version:
    lock = CONSTRAINTS.read_text(encoding="utf-8")
    match = re.search(rf"^{re.escape(name)}==(\S+)", lock, re.MULTILINE)
    assert match is not None, f"{name} is not in the lock"
    return Version(match.group(1))


def _next_breaking_line(locked: Version) -> str:
    """Return the first release line after ``locked`` that may break callers."""
    if locked.major == 0:
        return f"0.{locked.minor + 1}"
    return str(locked.major + 1)


def _is_bounded_to_its_line(specifier: SpecifierSet, locked: Version) -> bool:
    upper_bounds = [str(spec) for spec in specifier if spec.operator == "<"]
    return (
        locked in specifier
        and upper_bounds == [f"<{_next_breaking_line(locked)}"]
        and {spec.operator for spec in specifier} == {">=", "<"}
    )


def test_every_runtime_dependency_is_bounded_to_its_locked_line() -> None:
    # given
    requirements = _runtime_requirements()

    # when
    unbounded = [
        str(entry)
        for entry in requirements
        if not _is_bounded_to_its_line(entry.specifier, _locked(entry.name))
    ]

    # then
    assert requirements
    assert unbounded == []


@pytest.mark.parametrize(
    "declared,locked,expected",
    [
        pytest.param(">=0.28.2,<0.29", "0.28.2", True, id="zero-minor-line"),
        pytest.param(">=0.29.0,<0.30", "0.29.0", True, id="deliberate-widening"),
        pytest.param(">=6.0.5,<7", "6.2.0", True, id="major-line"),
        pytest.param(">=0.28.1,<0.30", "0.28.1", False, id="spans-two-minors"),
        pytest.param(">=6.0.5,<8", "6.2.0", False, id="spans-two-majors"),
        pytest.param(">=0.28.1", "0.28.1", False, id="unbounded"),
        pytest.param(">=0.28.2,<0.29", "0.28.1", False, id="lock-below-floor"),
        pytest.param("<0.29", "0.28.1", False, id="no-floor"),
    ],
)
def test_the_bounded_line_policy(declared: str, locked: str, expected: bool) -> None:
    # given / when
    verdict = _is_bounded_to_its_line(SpecifierSet(declared), Version(locked))

    # then
    assert verdict is expected
