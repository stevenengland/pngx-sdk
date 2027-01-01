"""Built artifacts carry the metadata a consumer's tools rely on."""

import re
import tarfile
import tomllib
from email.message import Message
from email.parser import Parser
from pathlib import Path

import pytest
from packaging.requirements import Requirement

from tests.artifacts._installed_artifact import (
    ARTIFACT_KINDS,
)

pytestmark = pytest.mark.timeout(900)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _declared_requirements() -> dict[str, Requirement]:
    with (REPO_ROOT / "pyproject.toml").open("rb") as handle:
        dependencies = tomllib.load(handle)["project"]["dependencies"]
    return {Requirement(entry).name: Requirement(entry) for entry in dependencies}


def _locked_version(name: str) -> str:
    lock = (REPO_ROOT / "requirements" / "constraints.txt").read_text(encoding="utf-8")
    match = re.search(rf"^{re.escape(name)}==(\S+)", lock, re.MULTILINE)
    assert match is not None
    return match.group(1)


@pytest.mark.parametrize("kind", ARTIFACT_KINDS)
def test_the_artifact_ships_its_typing_marker(artifact_environment, kind):
    # given
    report = artifact_environment(kind).probe()

    # when
    classifiers = report["classifiers"]

    # then
    assert report["py_typed"] is True
    assert "Typing :: Typed" in classifiers


@pytest.mark.parametrize("kind", ARTIFACT_KINDS)
def test_the_artifact_requires_exactly_the_declared_dependencies(
    artifact_environment, kind
):
    # given
    requires_dist = artifact_environment(kind).probe()["requires_dist"]

    # when
    shipped = {Requirement(entry).name: Requirement(entry) for entry in requires_dist}

    # then
    assert shipped == _declared_requirements()


@pytest.mark.parametrize("kind", ARTIFACT_KINDS)
def test_a_clean_install_resolves_the_dependencies_through_the_lock(
    artifact_environment, kind
):
    # given
    installed = artifact_environment(kind).probe()["installed"]

    # when
    resolved = {name: installed[name] for name in _declared_requirements()}

    # then
    assert resolved == {name: _locked_version(name) for name in resolved}


@pytest.mark.parametrize("kind", ARTIFACT_KINDS)
def test_a_clean_install_can_open_encrypted_pdf_files(artifact_environment, kind):
    # given
    installed = artifact_environment(kind).probe()["installed"]

    # when / then
    assert {"pypdf", "cryptography"} <= installed.keys()


def _sdist_pkg_info(sdist: Path) -> Message:
    with tarfile.open(sdist, "r:gz", encoding="utf-8") as archive:
        member = next(
            entry
            for entry in archive.getmembers()
            if entry.name.count("/") == 1 and entry.name.endswith("/PKG-INFO")
        )
        handle = archive.extractfile(member)
        assert handle is not None
        return Parser().parsestr(handle.read().decode("utf-8"))


def test_the_uploaded_sdist_declares_its_spdx_license(artifact_path):
    # given
    pkg_info = _sdist_pkg_info(artifact_path("sdist"))

    # when
    classifiers = pkg_info.get_all("Classifier") or []

    # then
    assert pkg_info.get_all("License-Expression") == ["MIT"]
    assert pkg_info.get_all("License-File") == ["LICENSE"]
    assert [entry for entry in classifiers if entry.startswith("License ::")] == []


@pytest.mark.parametrize("kind", ARTIFACT_KINDS)
def test_the_license_is_an_spdx_expression(artifact_environment, kind):
    # given
    report = artifact_environment(kind).probe()

    # when
    license_classifiers = [
        entry for entry in report["classifiers"] if entry.startswith("License ::")
    ]

    # then
    assert report["license_expression"] == ["MIT"]
    assert report["license_files"] == ["LICENSE"]
    assert license_classifiers == []


@pytest.mark.parametrize("kind", ARTIFACT_KINDS)
def test_the_artifact_declares_the_verified_python_range(artifact_environment, kind):
    # given
    report = artifact_environment(kind).probe()

    # when
    classifiers = report["classifiers"]

    # then
    assert report["requires_python"] == [">=3.12"]
    for minor in ("3.12", "3.13", "3.14"):
        assert f"Programming Language :: Python :: {minor}" in classifiers
