# pypaperless behind a replaceable backend

**Status:** accepted

---

## Context

`pngx` needs a client for the REST API of Paperless-ngx. `pypaperless` is a
maintained, typed library that covers it. Writing our own client first would
delay every command.

The library may still have to go one day. It has made breaking changes between
major versions, each major version supports a certain range of servers, and
this project may want a client of its own that becomes a public SDK. If the
command line used the library directly, its models and errors would spread
through every command, and replacing it would mean a rewrite.

## Decision

`pypaperless` does the talking, behind a contract that belongs to this project.

1. The contract is the package `_backend`: the protocol `Backend`, plain data
   types, and `BackendError` with an `ErrorKind`. It imports no library.
2. The adapter is the subpackage `_backends/_pypaperless`. It is the only code
   that imports `pypaperless`, `httpx` or `pydantic`.
3. `open_backend` in `_backends/_factory.py` is the only place that names an
   adapter.
4. The protocol is async, because the library is. The command line starts the
   event loop.
5. The protocol grows with the commands. It holds no operation without a
   command that uses it, except the first one, `server_info`, which proves the
   boundary.
6. The contract is tested at HTTP level: the tests answer requests and check
   what the backend returns or raises. They survive a change of the library.

## Alternatives

- **Use pypaperless directly in the commands.** This is less code today. Every
  command would then depend on its models, and its error objects, which can
  hold the API token, would reach the output code.
- **Write our own client now.** This gives full control. It also means
  maintaining a client for an API that an existing library already covers,
  before the first command works.
- **Mirror the whole library in the protocol.** The commands could then grow
  without touching the contract. The contract would copy the library's shape,
  and a replacement would have to rebuild all of it.
- **Offer adapters as plugins or extras.** Nobody has asked to choose. One
  dependency and one line in the factory are enough.
- **Hide the async library behind a sync protocol.** The commands would look
  simpler. Resolving names and following tasks gain from concurrent requests,
  and a sync wrapper would give that away.

## Consequences

- Replacing the library means a new subpackage, one line in the factory and a
  changed dependency. [Architecture](../architecture.md#replacing-pypaperless)
  lists the steps.
- Every operation needs its own types and a translation in the adapter. This
  is the price of the boundary.
- `pypaperless` 6 needs Python 3.12, so this project does too.
- `pypaperless` 6 speaks REST API version 10, so `pngx` needs Paperless-ngx 3.0
  or newer.
- A message in `BackendError` never quotes the library's error, because that
  can carry the API token. Some detail from the server is lost.
