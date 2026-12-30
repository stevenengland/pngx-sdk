# Architecture

> If this file differs from `src/`, `src/` wins. Update this file.

This is a short module map for orientation. The details live in the code and
its docstrings.

## Public surface

The public surface is the `pngx` command: its arguments, its output and its
exit code. Every module below `pngx_sdk` has a leading underscore and is
internal. It may change without notice. No Python API is promised yet.

## Module map (`src/pngx_sdk/`)

| Path | Role |
|---|---|
| `__main__.py` | Entry point for `python -m pngx_sdk`. |
| `_cli/_app.py` | Root of the command line. `run_cli` is what the `pngx` script calls. |
| `_cli/_version.py` | The `--version` report. |
| `_backend/_port.py` | The `Backend` protocol: the operations a backend offers. |
| `_backend/_connection.py` | `Connection`: server address and API token. The token stays out of `repr`. |
| `_backend/_server_info.py` | `ServerInfo`: the versions a server reports. |
| `_backend/_backend_error.py` | `BackendError`, the one error a backend raises. |
| `_backend/_error_kind.py` | `ErrorKind`: the stable reason of a failure, and whether a retry may help. |
| `_backends/_factory.py` | `open_backend`, the one place that chooses the backend. |
| `_backends/_pypaperless/` | The adapter for `pypaperless`: one module for the client, one for error translation. |

## Direction of dependencies

```text
_cli ──> _backends/_factory ──> _backends/_pypaperless ──> pypaperless, httpx
  │                                       │
  └──────────────> _backend <─────────────┘
```

- `_cli` uses the types and the protocol of `_backend`. It gets an open
  backend from the factory. It never names a library.
- `_backend` imports nothing from the other packages.
- `_backends/_pypaperless` is the only code that imports `pypaperless`,
  `httpx` or `pydantic`. None of their types or errors leaves it.

The tests in `tests/architecture/` hold these rules.

`_cli` does not use a backend yet, because no command needs one.

## How the backend grows

The protocol holds only what a command uses. Today that is `server_info`,
which proves that the boundary works. Each new command adds one slice, in one
change:

1. The operation in the `Backend` protocol, with its own input and result
   types in `_backend`.
2. The implementation in the adapter.
3. A contract test in `tests/backend/`.
4. The command in `_cli`, with its tests.

Do not add an operation because the library happens to offer it. Every
operation is one more thing a replacement has to provide.

## Contract tests

The tests in `tests/backend/` open a backend through the factory and answer
its HTTP requests themselves. They check what the backend returns and raises
for a given answer of the server. They do not look at the library. The same
tests therefore judge a replacement.

## Replacing pypaperless

1. Add a subpackage next to the present one, for example `_backends/_native/`.
   It provides a function that takes a `Connection` and returns an async
   context manager with a `Backend`.
2. Implement every operation of the protocol. Raise `BackendError` with the
   fitting `ErrorKind`. Keep the API token out of every message.
3. Point `open_backend` in `_backends/_factory.py` to the new function.
4. Run the contract tests and the E2E tests. The contract tests must pass
   without a change to their expectations. A difference is either a bug in the
   new adapter or a detail of the old library that leaked into the contract.
5. Move the import allowance in `tests/architecture/` from the old subpackage
   to the new one.
6. Replace the dependency in `pyproject.toml` and run `python tools/lock.py`.
7. Delete `_backends/_pypaperless/`.

Nothing in `_cli` changes. The
[decision record](decisions/pypaperless-behind-a-replaceable-backend.md)
gives the reasons for this design.
