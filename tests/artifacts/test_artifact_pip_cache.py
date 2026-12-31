"""An artifact install takes the built file, not a wheel pip cached earlier."""

import os
import zipfile
from pathlib import Path

import pytest

from tests.artifacts._installed_artifact import InstalledArtifact
from tests.artifacts._tiny_sdist import write_tiny_sdist

# Creating two venvs outlasts the suite's 5 s default.
pytestmark = pytest.mark.timeout(900)


def _install(sdist: Path, root: Path, pip_cache: Path) -> InstalledArtifact:
    root.mkdir()
    constraints = root / "constraints.txt"
    constraints.touch()
    return InstalledArtifact.create(
        kind="sdist",
        artifact=sdist,
        root=root,
        constraints=constraints,
        # The developer's own pip settings could switch the cache off or move it.
        extra_environment={
            "PIP_CONFIG_FILE": os.devnull,
            "PIP_CACHE_DIR": str(pip_cache),
        },
    )


def _modules_through_the_cache(
    installed: InstalledArtifact, sdist: Path, output: Path
) -> list[str]:
    """Build ``sdist`` as a plain pip call does, reading and filling pip's cache.

    Args:
        installed: The installation whose pip does the build.
        sdist: The sdist to build.
        output: The directory for the wheel.

    Returns:
        The modules in the wheel pip came up with.
    """
    pip = (str(installed.python), "-m", "pip", "wheel", "--no-deps")
    requirement = f"pngx-sdk @ {sdist.as_uri()}"
    completed = installed.run(*pip, "--wheel-dir", str(output), requirement)
    assert completed.returncode == 0, completed.stderr
    wheel = next(output.glob("*.whl"))
    with zipfile.ZipFile(wheel) as archive:
        return sorted(name for name in archive.namelist() if name.endswith(".py"))


def test_a_rebuilt_sdist_is_installed_although_pip_cached_the_earlier_one(tmp_path):
    # given
    pip_cache = tmp_path / "cache"
    sdist = write_tiny_sdist(tmp_path)
    earlier = _install(sdist, tmp_path / "earlier", pip_cache)
    stale = _modules_through_the_cache(earlier, sdist, tmp_path / "first")
    write_tiny_sdist(tmp_path, "added")
    assert _modules_through_the_cache(earlier, sdist, tmp_path / "second") == stale

    # when
    rebuilt = _install(sdist, tmp_path / "rebuilt", pip_cache)

    # then
    assert rebuilt.probe()["imported"] == ["pngx_sdk", "pngx_sdk.added"]
