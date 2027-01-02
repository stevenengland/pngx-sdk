"""Architecture invariant: one script sets up every development environment.

``tools/setup_dev.sh`` is the single home of the install steps. The dev
container runs it, and ``docs/development.md`` sends everybody else to it. An
install step written down in either place instead would give a contributor on
a VM a different environment from the container.
"""

import pathlib
import re
from collections.abc import Iterable, Iterator

import pytest

_ROOT = pathlib.Path(__file__).parents[2]
_POST_CREATE = _ROOT / ".devcontainer" / "post-create.sh"
_GUIDE = _ROOT / "docs" / "development.md"
_FENCE = "```"
_CLOUD_HEADING = "## Cloud sessions"
_SCRIPT = re.compile(r"^(?:bash )?(?:\./)?tools/setup_dev\.sh\b")
_INSTALL_STEP = re.compile(r"^(?:python3? -m )?(?:pip install|pre[-_]commit install)\b")


def _executed_lines() -> list[str]:
    return [
        line.strip() for line in _POST_CREATE.read_text(encoding="utf-8").splitlines()
    ]


def _fenced(lines: Iterable[str]) -> Iterator[str]:
    inside = False
    for line in lines:
        if line.strip().startswith(_FENCE):
            inside = not inside
        elif inside:
            yield line.strip()


def _documented_lines() -> list[str]:
    return list(_fenced(_GUIDE.read_text(encoding="utf-8").splitlines()))


def _section(heading: str) -> list[str]:
    _, _, rest = _GUIDE.read_text(encoding="utf-8").partition(f"{heading}\n")
    return rest.partition("\n## ")[0].splitlines()


def _install_steps(lines: Iterable[str]) -> list[str]:
    return [line for line in lines if _INSTALL_STEP.match(line)]


def test_the_dev_container_runs_the_setup_script() -> None:
    assert any(map(_SCRIPT.match, _executed_lines()))


def test_the_guide_sends_a_contributor_to_the_setup_script() -> None:
    documented = [line for line in _documented_lines() if _SCRIPT.match(line)]

    assert any(line.endswith("--venv") for line in documented)
    assert any(not line.endswith("--venv") for line in documented)


def test_a_cloud_session_gets_a_virtual_environment() -> None:
    """The pip of a cloud image belongs to Debian, and pip cannot replace it."""
    calls = [line for line in _fenced(_section(_CLOUD_HEADING)) if _SCRIPT.match(line)]

    assert calls
    assert all(line.endswith("--venv") for line in calls)


def test_neither_place_repeats_an_install_step_of_the_script() -> None:
    repeated = _install_steps([*_executed_lines(), *_documented_lines()])

    assert not repeated, f"these steps belong in tools/setup_dev.sh: {repeated}"


@pytest.mark.parametrize(
    "step",
    [
        "python -m pip install -r requirements/dev.txt",
        "pip install -e . --no-deps",
        "python -m pre_commit install",
        "pre-commit install",
    ],
)
def test_the_guard_notices_an_install_step(step: str) -> None:
    assert _install_steps([step]) == [step]
