# Contributing

Thank you for your interest in contributing. This guide covers what you need
to get started.

## Development setup

The full walkthrough is in **[docs/development.md](docs/development.md)**.

In short: open the project in VS Code and choose *Reopen in Container*. On a
VM or a laptop without the container, run `tools/setup_dev.sh --venv`. Both
install the pre-commit hooks, the linters and the tests.

### Quality checks

```bash
python ./tools/checks.py           # Black + Flake8 + MyPy + Pyright + actionlint + ShellCheck
```

### Tests

```bash
python ./tools/tests.py --short          # Unit tests
python ./tools/tests.py --short --e2e    # E2E only (requires Docker)
python ./tools/tests.py --short --all    # Unit + E2E
```

### Pre-commit hooks

Hooks run automatically on `git commit`: `detect-secrets`, `black`, `flake8`,
`mypy`, `pyright`, `actionlint`, `shellcheck`, `check-mockito`,
`check-no-basic-config` and `check-no-private-import`. The
[pre-commit hooks](docs/development.md#pre-commit-hooks) section of the
development guide says what each one enforces.

When you commit through tooling, use a timeout of at least **120 seconds**.
Pyright in particular can be slow.

## Commit and branch conventions

This project follows [Conventional Commits](https://www.conventionalcommits.org/):

```text
<type>(<scope>): <short description>
```

Common types: `feat`, `fix`, `refactor`, `docs`, `chore`, `ci`, `test`.

Name branches like this:

| Context | Pattern | Example |
|---|---|---|
| Issue work | `issue-<NN>` | `issue-42` |
| Feature (no issue) | `feat/<slug>` | `feat/document-search` |
| Bug fix (no issue) | `fix/<slug>` | `fix/upload-status` |

## Pull requests

Before you open a PR, make sure of these points:

- All pre-commit hooks pass. Check with `pre-commit run --all-files`.
- Coverage is 90% or more. `--cov-fail-under=90` enforces it.
- Behaviour changes are tested. Unit tests use
  [mockito](https://pypi.org/project/mockito/) and E2E tests use
  [testcontainers](https://pypi.org/project/testcontainers/).
- A new command follows the [CLI design](docs/cli_design.md) and the
  [architecture](docs/architecture.md).
- Test data is invented. Nothing comes from a real Paperless-ngx.
- The PR title follows the Conventional Commits format. It is used to generate
  the release notes.
- Documentation follows the [writing style](docs/writing_style.md).

## Reporting security issues

See [SECURITY.md](SECURITY.md) for how to report a vulnerability.
