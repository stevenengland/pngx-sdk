"""Only a change of an existing ``version.txt`` is a release.

The tagging job compares ``version.txt`` between the pushed commit and its
first parent, and every new tag is published to PyPI. The commit that brings
``version.txt`` into the repository has nothing to compare with: it must not
publish the bootstrapped package, and it must not fail the job either, which
is what the tagging action does when the parent has no version to read. So the
job looks the file up in the parent first and skips the action without it.

The lookup is shell inline in the workflow. These tests take it from the
parsed YAML and run it against scratch repositories, on Linux only, because it
is written for the ``ubuntu-latest`` runner.
"""

import subprocess
import sys
from pathlib import Path
from typing import Any, Dict

import pytest

from tests.tooling._release_workflow import DETECT, RELEASE, jobs, run_script

LOOKUP = "parent-version-file"
TAGGING_ACTION = "salsify/action-detect-and-tag-new-version@"
VERSION_FILE = "version.txt"

pytestmark = pytest.mark.skipif(
    sys.platform != "linux", reason="the step runs on the ubuntu-latest runner"
)


def _step(**wanted: str) -> Dict[str, Any]:
    return next(
        step
        for step in jobs(RELEASE)[DETECT]["steps"]
        if all(str(step.get(key, "")).startswith(text) for key, text in wanted.items())
    )


def _git(repo: Path, *args: str) -> None:
    identity = ("-c", "user.name=t", "-c", "user.email=t@example.invalid")
    subprocess.run(["git", *identity, *args], cwd=repo, check=True, capture_output=True)


def _commit(repo: Path, name: str, text: str) -> None:
    (repo / name).write_text(text, encoding="utf-8")
    _git(repo, "add", name)
    _git(repo, "-c", "commit.gpgsign=false", "commit", "--no-verify", "-m", name)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    created = tmp_path / "repo"
    created.mkdir()
    _git(created, "init", "--quiet")
    return created


def _parent_version_file(repo: Path) -> str:
    """Return the ``blob`` output of the lookup step at the repository's HEAD."""
    output = repo.parent / "github_output"
    exit_code = run_script(
        str(_step(id=LOOKUP)["run"]), repo, {"GITHUB_OUTPUT": str(output)}
    )
    assert exit_code == 0
    return output.read_text(encoding="utf-8").strip().removeprefix("blob=")


def test_the_tagging_action_runs_only_when_the_parent_has_a_version_file() -> None:
    # given / when
    tagging = _step(uses=TAGGING_ACTION)

    # then
    assert tagging["if"] == f"steps.{LOOKUP}.outputs.blob"


def test_a_root_commit_has_no_parent_version_file(repo: Path) -> None:
    # given
    _commit(repo, VERSION_FILE, "0.1.0")

    # when / then
    assert _parent_version_file(repo) == ""


def test_the_commit_that_adds_the_version_file_has_none_in_its_parent(
    repo: Path,
) -> None:
    # given
    _commit(repo, "README.md", "seed")
    _commit(repo, VERSION_FILE, "0.1.0")

    # when / then
    assert _parent_version_file(repo) == ""


def test_a_merge_that_adds_the_version_file_has_none_in_its_first_parent(
    repo: Path,
) -> None:
    # given
    _commit(repo, "README.md", "seed")
    _git(repo, "switch", "--create", "topic")
    _commit(repo, VERSION_FILE, "0.1.0")
    _git(repo, "switch", "-")
    _git(repo, "merge", "--no-ff", "--no-verify", "-m", "merge", "topic")

    # when / then
    assert _parent_version_file(repo) == ""


def test_a_commit_that_changes_the_version_file_finds_it_in_its_parent(
    repo: Path,
) -> None:
    # given
    _commit(repo, VERSION_FILE, "0.1.0")
    _commit(repo, VERSION_FILE, "0.2.0")

    # when / then
    assert _parent_version_file(repo) != ""
