# Development guide

There are three ways to work on this project: the dev container, a dedicated
VM or laptop, and a cloud session. All three use the same script,
`tools/setup_dev.sh`. It is the only place that holds an install step.

It installs the pinned development tools, the package itself in editable mode
and the pre-commit hooks. Run it again after a change to the requirements. It
is safe to repeat.

## Dev container

1. Open this project in VS Code.
2. When prompted, choose **Reopen in Container**.
3. Wait until the container is built and `post-create.sh` is done.

The container needs Docker on the host. On Windows, use WSL. The
[dev container notes](../.devcontainer/README.md) cover dotfiles, personal
mounts and a password for `sudo`.

The tools are installed into the system Python of the container. The container
is the isolation, so create no virtual environment in it. After a change to the
requirements, run the script again without an option:

```bash
tools/setup_dev.sh
```

## Dedicated VM or laptop

You need Git and Python 3.12 or newer as `python3`. Use 3.12 if you can. It is
the version of the dev container, and `tools/lock.py` refuses any other.

```bash
tools/setup_dev.sh --venv
source .venv/bin/activate
python ./tools/checks.py --short
python ./tools/tests.py --short
```

The first command creates `.venv` when it is missing. Activate it in every new
shell. A `git commit` needs it too, because the hooks call the installed tools.

The E2E tests also need Docker. The checks and the unit tests work without it.

## Cloud sessions

A cloud session uses a virtual environment, like a VM:

```bash
tools/setup_dev.sh --venv
source .venv/bin/activate
```

Without `--venv` the script fails there. `pip-tools` needs a newer `pip` than
the one Debian installed in the image, and `pip` cannot replace a package that
belongs to Debian.

Put the first command into the setup script of the cloud environment. Each
session then starts with the tools in `.venv`. Activate it in every new shell
and before a `git commit`.

- `python3` must be 3.12 or newer.
- The network rules must allow PyPI and GitHub. The hooks come from GitHub.
- The E2E tests need a running Docker daemon and access to Docker Hub. Their
  images come from there. When `docker version` finds no daemon, start
  `dockerd` in the background.
- The first `git commit` downloads the hooks and takes longer than the next.

## Quality checks

```bash
python ./tools/checks.py              # Run all: Black + Flake8 + MyPy + Pyright + actionlint + ShellCheck
python ./tools/checks.py black        # Run a single check
python ./tools/checks.py flake8 src   # Run a single check on a path
```

The other single checks are `mypy`, `pyright`, `actionlint` and `shellcheck`.
Add `--short` for one line per passed check.

actionlint reads the tracked workflows in `.github/workflows/`, and also checks
the shell in their `run:` blocks. shellcheck reads every tracked `*.sh`. Both
take their files from `git ls-files`. A new file counts once Git knows it.

Fix a finding where it is. Never suppress it. A finding that cannot be fixed
cleanly goes to the maintainer.

## Tests

```bash
python ./tools/tests.py --short       # Unit tests (filtered output)
python ./tools/tests.py --short --e2e # E2E tests (requires Docker)
python ./tools/tests.py --short --all # Both
python ./tools/tests.py               # Full pytest output
```

| Directory | What it tests |
|---|---|
| `tests/cli/` | The `pngx` command: arguments, output and exit code. |
| `tests/backend/` | The backend contract at HTTP level, without a server. |
| `tests/pdf/` | The reading of PDF files. `_built_pdf.py` writes them in code, with invented text. |
| `tests/architecture/` | The rules of the code base and of the documentation. |
| `tests/tooling/` | The scripts in `tools/` and the workflows. |
| `tests/e2e/` | The backend and the `pngx` command against a real server. |
| `tests/artifacts/` | The built package, as a user installs it. |

The unit run needs 90% coverage. A run of single files skips that check.

A run without a path uses one worker per CPU, through
[pytest-xdist](https://pytest-xdist.readthedocs.io/). So a test must not depend on
another one, nor on its order. Pass `-n 0` to run everything in one process. A run
of single files always does.

Most tests in `tests/cli/` run `pngx` in the test process, so that coverage and
mockito see it. A test that needs a real process, for example to send a signal,
starts one.

A shared fixture hides your own settings from every test. It clears the `PNGX_`
variables and points `PNGX_CONFIG_DIR` to a temporary directory. Another one hides
your keyring. A test that needs one chooses it out of `tests/_keyring_backends.py`.
`PNGX_ARTIFACT_DIST` stays, because the artifact tier reads it.

### E2E tier

`tests/e2e/` starts Paperless-ngx and Redis as containers with
[testcontainers](https://pypi.org/project/testcontainers/). The images come from
Docker Hub, and their versions are pinned. The first run downloads them and
takes some minutes. The tests create everything they need. They never touch a
server of yours. A second Paperless-ngx has other settings. Its language is
German, because the language decides what `--query` finds, and it refuses a file that
it already has. It reads only the first two pages of a scan, so that a test can show
missing text.

The files form three groups that run side by side. Each group starts servers of its
own, which takes up to six of them and about 4 GB of memory. `tests/e2e/_server_groups.py`
assigns the groups. Put a new file into the one that takes the least time.

### Artifact tier

`tests/artifacts/` installs the built wheel and the built sdist into fresh
virtual environments, constrained by `requirements/constraints.txt`. It then
checks each installation from outside the source tree.

```bash
python tools/build.py
python ./tools/tests.py --short tests/artifacts
```

The tier needs network access and a fresh build. Rebuild after any change to
the code, `pyproject.toml` or `MANIFEST.in`. Otherwise the tests judge stale
files. It runs only when you name a target inside `tests/artifacts`, so no
other run creates virtual environments. The installs bypass pip's cache, so
they never pick up a wheel from an earlier build.

In a pull request, one job builds the package for every platform and Python version.
They all test that same build, and they start while `check_and_coverage` is still
running. That job builds and tests a package of its own, because it is the only
required check.

## The documentation contract

`tests/architecture/test_documentation_contract.py` checks every tracked `.md`
file:

- Every `pngx` invocation parses against the real command line.
- Every local link points at a file that exists, and a `#fragment` names a
  heading in it.
- The guides name every configured pre-commit hook.
- The bug report template and the security policy warn about sensitive data.

The contract never executes a documented command. It only parses it.

A planned command does not parse yet. Write it without the program name, as in
`search`. The changelog and the decision records may name old commands. Only
their links are checked.

## Text encoding

Every text read or write under `tests/` and `tools/` names its encoding, as in
`encoding="utf-8"`. Without it, Python uses the encoding of the system, which
differs on Windows. A `subprocess` call that decodes output also passes
`errors="replace"`.

## Dependency automation

`requirements/constraints.txt` is the lock. It pins every package, direct and
indirect. `pip-compile` generates it from three inputs:

- `pyproject.toml` holds the ranges of the runtime dependencies.
- `requirements/dev-compile.in` holds the names of the development tools.
- `requirements/overrides.in` holds deliberate pins of indirect dependencies.

Never edit the lock by hand. Regenerate it:

```bash
python tools/lock.py                            # after a change to an input
python tools/lock.py --upgrade-package urllib3  # move one pin, for example for pip-audit
python tools/lock.py --check                    # what CI runs
```

A plain run keeps every pin that is still valid. It never clears a `pip-audit`
finding by itself. Name the affected package. If a range or another package
blocks the fixed version, change the input, never the lock.

[Renovate](https://docs.renovatebot.com/) opens the updates once a week. It
regenerates the lock with every change to an input. The dependency dashboard
issue lists what is pending.

| Update | Where it lands | Automerge |
|---|---|---|
| Runtime dependency | Lower bound in `pyproject.toml`, plus the lock | Patch and minor only |
| Development tool or indirect dependency | The lock | Yes |
| Pin in `requirements/overrides.in` | That file, plus the lock | No |
| `pip-tools` | See below | No |
| GitHub action, container image, dev container feature | The file that names it | No |

`typer` stays within its current 0.x minor, because a new minor may break its
API. A new major of `pypaperless` is a manual change too. Read its migration
notes and check the [adapter](architecture.md#replacing-pypaperless).
So is a new major of `pypdf`. Run `tests/pdf/` after it. A new major of `cryptography`
should not wait, because only the newest version gets security fixes. Its lower bound
stays at version 48, because later ones have no wheels for Intel Macs and 32-bit
Windows. Renovate therefore raises only its upper bound, for a new major. A smaller
update moves the lock alone.

### Upgrading pip-tools

A new version of `pip-tools` can change the generated lock. Its version stands
in two places that must agree:

1. Set it in `requirements/dev-compile.in`.
2. Set it in `constraints.pipTools` in `.github/renovate.json5`.
3. Run `python tools/lock.py` and commit the result.

### Upgrading the development Python

The Python version in `.devcontainer/Dockerfile` is the development Python.
These move together with it:

- `python-version` in every workflow job that uses a single version
- `constraints.python` in `.github/renovate.json5`
- the lock, regenerated under the new version

## Pre-commit hooks

The hooks run on every `git commit`.

| Hook | What it does |
|---|---|
| `detect-secrets` | Looks for credentials. It runs first, so a rejected commit fails before the slow checks. |
| `black` | Checks the formatting. |
| `flake8` | Lints with wemake-python-styleguide. |
| `mypy` | Checks the types. |
| `pyright` | Checks the types with the engine of Pylance. |
| `actionlint` | Lints the workflows when a commit touches one. |
| `shellcheck` | Lints the shell scripts when a commit touches one. |
| `check-mockito` | Rejects `unittest.mock` and `monkeypatch.setattr` in tests. This project mocks with mockito. |
| `check-no-basic-config` | Rejects `logging.basicConfig`. |
| `check-no-private-import` | Rejects imports of underscore modules in tests. The exceptions are listed in `.pre-commit-config.yaml`. A single line in a test can carry a `# private-import-allow:` comment with a reason. |

The last three come from
[sten-precommit-hooks](https://github.com/stevenengland/sten-precommit-hooks).

Run all of them by hand:

```bash
pre-commit run --all-files
```

A commit through tooling needs a timeout of at least **120 seconds**. Pyright in
particular can be slow.

## Secret scanning

`detect-secrets` runs as the first pre-commit hook and again in
`code_security.yml`. Both read the same `.secrets.baseline`. The workflow also
catches a commit that skipped the hook. The
[decision record](decisions/detect-secrets-for-credential-scanning.md) gives the
reasons.

The baseline lists verified false positives. When a new test value trips the
scanner, mark the line:

```python
_TOKEN = "not-a-real-token"  # pragma: allowlist secret
```

For more than a single value, scan again and audit each entry. The command is
not among the development tools. Install the version that
`.pre-commit-config.yaml` names, for example with `pipx`.

```bash
detect-secrets scan --baseline .secrets.baseline
detect-secrets audit .secrets.baseline
```

Never add an entry that you have not looked at.

The version of the scanner stands only in `.pre-commit-config.yaml`, and the
workflow reads it from there. No automation upgrades it. After a manual upgrade,
scan and audit again.

This runs the scan of the workflow locally:

```bash
git ls-files -z | xargs -0 detect-secrets-hook --baseline .secrets.baseline
```

Both scans read the present files only. If a real token was ever committed,
revoke it in Paperless-ngx first. Removing it from the history is not enough.

## Cutting a release

A release needs no manual tag and no upload by hand.

1. Change `version.txt` on a branch, for example from `0.2.0` to `0.3.0`.
2. Open a pull request and merge it to `main`.
3. `release_publishing.yml` starts on that push.

The workflow does this:

- It creates a Git tag when `version.txt` has changed.
- It builds the package once and records a checksum of each file.
- It runs the checks, the unit tests, the E2E tests and the artifact tier on
  that build.
- When all of this passed, it uploads that build to PyPI and to Test PyPI.
- It publishes the release notes from the drafted ones. Then
  `changelog_updating.yml` opens a pull request that updates `CHANGELOG.md`.

A push that leaves `version.txt` unchanged builds and tests, and publishes
nothing. `[skip ci]` in the pushed commit message suppresses the whole run, so
that version is neither tagged nor published.

The tag comes first. When a later step fails, the tag stays without a published
version.

The first release is `0.1.0`. `version.txt` starts at `0.0.0`, and the push that
adds the file releases nothing. The first later push that changes it does.

### Test releases

Start the workflow by hand to publish a `.devN` version to Test PyPI:

```bash
gh workflow run release_publishing.yml --ref main
```

The run finds the highest `.devN` on Test PyPI and builds the next one. It
creates no tag, changes no file and never publishes to PyPI. It publishes only
from `main`.

To withdraw a test release, yank it on Test PyPI. Do not delete it. The index
keeps the file names of a deleted release reserved, so the next run may pick the
same number and fail. If that happened, give a higher minimum:

```bash
gh workflow run release_publishing.yml --ref main -f min_dev_number=6
```

### One-time setup

These settings live outside the repository. The workflows depend on them and
cannot check most of them.

1. Under Settings → Environments, create `pypi` and `testpypi`. Limit each to
   the branch `main`, with no tag rule. Add a required reviewer if every
   release should wait for an approval. Do this before the first release. A job
   creates a missing environment by itself, without any rule.
2. On pypi.org and test.pypi.org, add a pending publisher for the project
   `pngx-sdk`. It names the owner `stevenengland`, the repository `pngx-sdk`,
   the workflow `release_publishing.yml` and the environment: `pypi` on
   pypi.org, `testpypi` on test.pypi.org. No API token is stored anywhere.
3. Create two fine-grained personal access tokens that are limited to this
   repository. Store them as repository secrets.
   - `WORKFLOW_GENERAL_RW` publishes the release notes. It needs read and write
     access to contents and read access to pull requests. The token has to
     belong to a person, because a release made with the built-in token does
     not start the changelog workflow.
   - `RENOVATE_TOKEN` lets Renovate open branches, pull requests and the
     dashboard issue. It needs read and write access to contents, pull
     requests, issues, workflows and commit statuses, and read access to
     Dependabot alerts.
4. Require the check `check_and_coverage` on `main`. Renovate merges by itself,
   so this check is what guards `main`.
5. Under Settings → Actions, allow GitHub Actions to create pull requests. The
   changelog workflow opens one.
6. Turn on private vulnerability reporting. `SECURITY.md` sends reporters
   there. Secret scanning with push protection is free for a public repository,
   so turn it on too.
