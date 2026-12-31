"""The release workflow as its tests read it: the parsed YAML, its job ids and
which jobs publish.

``tests/tooling/test_release_publishing.py`` pins triggers, conditions and
permissions; ``tests/tooling/test_artifact_smoke_wiring.py`` pins the ``dist``
hand-off. Both read the workflow through this module, so renaming a job or
changing how a publisher is recognised is one edit. Tests that run a step's
script instead of reading it do so through :func:`run_script`.
"""

import os
import subprocess
from pathlib import Path
from typing import Any, Dict

from tests.tooling._workflows import WORKFLOWS, load_workflow

RELEASE = "release_publishing.yml"
DETECT = "detect-and-tag-new-version"
BUILD = "build-and-upload-artifacts"
SMOKE = "test-and-smoke"
TEST_PYPI = "pypi-test-publish"
PYPI = "pypi_publish"
PUBLISH_ACTION = "pypa/gh-action-pypi-publish@"
# What Actions runs for ``shell: bash``; the digest step relies on its -e.
RUNNER_BASH = ("bash", "--noprofile", "--norc", "-eo", "pipefail", "-c")

Job = Dict[str, Any]


def jobs(workflow: str) -> Dict[str, Job]:
    """Return the jobs of the workflow file named ``workflow``."""
    return dict(load_workflow(WORKFLOWS / workflow)["jobs"])


def publishes(job: Job) -> bool:
    """Tell whether ``job`` runs the PyPI publish action."""
    return any(
        str(step.get("uses", "")).startswith(PUBLISH_ACTION)
        for step in job.get("steps", [])
    )


def publishers(workflow_jobs: Dict[str, Job]) -> Dict[str, Job]:
    """Return the jobs among ``workflow_jobs`` that publish."""
    return {job_id: job for job_id, job in workflow_jobs.items() if publishes(job)}


def run_script(script: str, workdir: Path, env: Dict[str, str]) -> int:
    """Run a step's ``script`` in ``workdir`` the way the runner does.

    Returns:
        The script's exit code.
    """
    finished = subprocess.run(
        [*RUNNER_BASH, script],
        cwd=workdir,
        env={**os.environ, **env},
        capture_output=True,
        check=False,
    )
    return finished.returncode
