"""Each built artifact installs and runs as a clean consumer receives it."""

import zipfile
from pathlib import Path, PurePosixPath

import pytest

from tests.artifacts._installed_artifact import ARTIFACT_KINDS

# Creating a venv and installing from an index dwarfs the suite's 5 s default.
pytestmark = pytest.mark.timeout(900)


def _shipped_modules(wheel: Path) -> list[str]:
    with zipfile.ZipFile(wheel) as archive:
        sources = [
            PurePosixPath(name) for name in archive.namelist() if name.endswith(".py")
        ]
    dotted = [
        ".".join(
            source.parent.parts
            if source.name == "__init__.py"
            else source.with_suffix("").parts
        )
        for source in sources
    ]
    return sorted(name for name in dotted if not name.endswith(".__main__"))


@pytest.mark.parametrize("kind", ARTIFACT_KINDS)
def test_the_installed_version_is_the_artifact_version(artifact_environment, kind):
    # given
    installed = artifact_environment(kind)

    # when
    report = installed.probe()

    # then
    assert report["version"] == installed.version


@pytest.mark.parametrize("kind", ARTIFACT_KINDS)
def test_the_package_is_imported_from_the_clean_environment(artifact_environment, kind):
    # given
    installed = artifact_environment(kind)

    # when
    package_file = Path(str(installed.probe()["package_file"])).resolve()

    # then
    assert installed.venv.resolve() in package_file.parents


@pytest.mark.parametrize("kind", ARTIFACT_KINDS)
def test_every_shipped_module_imports_with_the_declared_dependencies(
    artifact_environment, artifact_path, kind
):
    # given
    shipped = _shipped_modules(artifact_path("wheel"))

    # when
    imported = artifact_environment(kind).probe()["imported"]

    # then
    assert "pngx_sdk" in shipped
    assert imported == shipped


@pytest.mark.parametrize("kind", ARTIFACT_KINDS)
def test_the_entry_points_report_the_installed_version(artifact_environment, kind):
    # given
    installed = artifact_environment(kind)

    # when
    console = installed.run_console_script("pngx", "--version")
    module = installed.run_module("pngx_sdk", "--version")

    # then
    for result in (console, module):
        assert result.returncode == 0, result.stderr
        assert result.stdout.splitlines()[0] == f"pngx {installed.version}"
