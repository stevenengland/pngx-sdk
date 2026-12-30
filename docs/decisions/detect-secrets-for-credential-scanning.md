# detect-secrets for credential scanning

**Status:** accepted

---

## Context

This repository is public, and its command line works with an API token. A
token that reaches a commit is public at once. The rules in `.gitignore`
protect files whose name gives them away. They do not see a token inside an
ordinary source file.

Tests also need strings that look like credentials and are none. A scanner
that cannot record those as harmless is soon switched off.

## Decision

Use **detect-secrets** with a committed `.secrets.baseline`, in two places:

- As the first pre-commit hook. A rejected commit fails before the slow type
  checkers run.
- In `code_security.yml`, over every tracked file, with the same baseline. The
  hook can be skipped, and a clone may never have installed it. The workflow
  runs on the pull request regardless.

The version is named once, in the `rev` of the hook. The workflow reads it from
there. A different version means a different set of plugins, and the baseline
depends on that set.

Every entry in the baseline is audited as a false positive. The baseline is a
list of verified exceptions. It is no record of what the tool happened to
find.

## Alternatives

- **gitleaks.** Its pre-commit hook needs a Go toolchain, which the
  development environments do not have. It allows exceptions by pattern and
  path, which would exempt whole test files. detect-secrets installs from PyPI
  and records the hash of one string in one file. A real credential next to an
  exception still trips it.
- **GitHub secret scanning alone.** It is a useful addition for a public
  repository. It knows the token formats of its partners. A Paperless-ngx token
  is a plain hexadecimal string.

## Consequences

- A fixture that trips the scanner needs a comment on its line or an entry in
  the baseline. Both are visible in review.
- Both copies read the present files only. A token that one commit adds and
  the next removes passes both. Such a token has to be revoked on the server.
- [Secret scanning](../development.md#secret-scanning) describes the daily
  handling.
