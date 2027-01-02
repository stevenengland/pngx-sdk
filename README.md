# pngx-sdk

[![Build](https://github.com/stevenengland/pngx-sdk/actions/workflows/code_testing.yml/badge.svg)](https://github.com/stevenengland/pngx-sdk/actions/workflows/code_testing.yml)
[![Python Versions](https://img.shields.io/badge/python-3.12%20%7C%203.13%20%7C%203.14-blue)](https://www.python.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/stevenengland/pngx-sdk/blob/main/LICENSE)

> *Paperless-ngx from the command line, for people and agents.*

> [!WARNING]
> **Pre-alpha.** The commands of the first version work, but they may still change.
> This is an unofficial project. It is not affiliated with
> [Paperless-ngx](https://docs.paperless-ngx.com/).

## What it does

`pngx` is a command line client for a Paperless-ngx server:

- Search documents by full text, tag, correspondent, type, date and custom
  field.
- Read the recognised text and the metadata of a document, and download its
  file.
- Upload a file and report what became of it: a new document, a duplicate or
  an error.
- Change the metadata of one or many documents. A dry run shows every change
  first.
- List and create tags, correspondents, document types and custom fields.

Each command prints a readable table in the terminal and a fixed JSON format on
request. The
[CLI design](https://github.com/stevenengland/pngx-sdk/blob/main/docs/cli_design.md)
explains the choices behind it. Deleting documents and managing users, permissions, mail
accounts or workflows are deliberately not part of it.

## Requirements

- Python 3.12, 3.13 and 3.14 are supported.
- Paperless-ngx 3.0 or newer.

## Installation

The package is not on PyPI yet. Install it from source:

```bash
pip install "git+https://github.com/stevenengland/pngx-sdk"
pngx --version
```

Update it from time to time:

```bash
pip install --force-reinstall "git+https://github.com/stevenengland/pngx-sdk"
```

This also installs the newest fitting version of every dependency. `pngx` reads PDF
files with [pypdf](https://github.com/py-pdf/pypdf), which often gets security fixes.
You have a fix only after such an update. `--upgrade` alone keeps the installed `pypdf`.

## Setup

Log in once with the address of your server and your API token. `pngx` asks for
both and does not show the token:

```bash
pngx auth login
pngx auth status
```

The last command says whether the server accepts the token, and whether the stored
token is encrypted. The token is stored in a file only you can read. On Windows the
access rights of your profile directory protect it. `pngx auth logout` removes it.

`pngx` encrypts the stored token when it has a key. The key is in the keyring of your
system, such as the macOS Keychain or the Windows Credential Manager. On a machine
without a keyring, set `PNGX_MASTER_PASSWORD` before you log in and for every later
run. With neither of them the token is stored unencrypted, and `pngx` warns you. It
never replaces an encrypted token by an unencrypted one. With `--require-encryption`,
`pngx auth login` stores nothing when it has no key. The encryption protects the
token in backups and on a lost disk. It does not stop a program that runs under your own
account. To make old copies of the file useless, remove the token in Paperless-ngx.

Scripts can use two environment variables instead, `PNGX_URL` and `PNGX_TOKEN`.
In a Bash shell, `read -rs` takes the token without showing it or keeping it in
the history:

```bash
export PNGX_URL=https://paperless.example.com
read -rs PNGX_TOKEN && export PNGX_TOKEN
pngx auth status
```

The
[reference](https://github.com/stevenengland/pngx-sdk/blob/main/skills/pngx/reference.md)
lists all flags. The
[conventions](https://github.com/stevenengland/pngx-sdk/blob/main/skills/pngx/conventions.md)
cover the settings file and the exit codes.

## Search

`search` finds documents whose title or recognised text holds every word.
Without a text it lists the newest documents.

```bash
pngx search "heating advance"
pngx search "heating advance" --json
pngx search "heating" --tag "Tax 2026" --correspondent Stadtwerke
pngx search heating --from 2026-01-01 --where "Amount>=100"
pngx search --empty Reference
```

`--tag`, `--correspondent` and `--document-type` narrow the search by a name or
an id. `--tag` can be repeated, and a document must then have all of these tags.
`--from` and `--to` narrow it by date, `--where` by the value of a custom field, and
`--empty` finds the documents without one. `--query` offers the query search of
Paperless-ngx, with "and", "or" and "not".

The last line of the table says how many documents match and how to get the next
page. The text does not search the name of the correspondent. Use
`--correspondent` for that.

## Read and download

`show` prints the metadata of one document, and `--text` adds its recognised
text. It warns when a document has little text for its number of pages, because
some text may be missing. `--by-page` reads the text page by page from the PDF and
names the pages without text. `download` saves its file in the current directory.

```bash
pngx show 1423
pngx show 1423 --text --by-page --pages 3-5
pngx download 1423
```

`download` leaves an existing file alone unless you add `--overwrite`.

## Change documents

`edit` changes title, date, correspondent, type, tags and custom fields of one or
many documents.

```bash
pngx edit 1423 1398 --add-tag "Tax 2026" --set-field "Reference=R-0815"
pngx edit 1423 1398 --add-tag "Tax 2026" --set-field "Reference=R-0815" --apply
```

The first run shows every value before and after and writes nothing. `--apply`
writes, and the output then says for each document what became of it.

## Upload

`upload` adds a file to the archive and waits until the server is done with it.

```bash
pngx upload bill.pdf --title "Heating bill" --tag "Tax 2026"
pngx upload bill.pdf --title "Heating bill" --tag "Tax 2026" --apply
```

The first run only shows the plan. `--apply` sends the file and reports the id of
the new document. A file that is already in the archive stops the command. When the
server needs more than 2 minutes, `--follow` waits again for the same upload.

## Tags and other master data

`tags`, `correspondents`, `document-types` and `custom-fields` each list their
entries and create new ones.

```bash
pngx tags list
pngx tags create "Tax 2027"
pngx tags create "Tax 2027" --apply
```

The first `create` only shows the change. `--apply` writes it. A name that is
similar to an existing one stops the command.

## Why the name says SDK

Today `pngx` leaves the talking to
[pypaperless](https://github.com/tb1337/pypaperless). That library sits
behind a small internal contract, so another one can replace it. A client
written in this project may do so later and become a public SDK. Until then the
`pngx` command is the only public API. The Python modules are internal.

## Development

The [development guide](https://github.com/stevenengland/pngx-sdk/blob/main/docs/development.md)
explains the setup, the checks and the tests. The
[architecture](https://github.com/stevenengland/pngx-sdk/blob/main/docs/architecture.md)
shows how the code is divided. Read
[CONTRIBUTING.md](https://github.com/stevenengland/pngx-sdk/blob/main/CONTRIBUTING.md)
before you open a pull request.

## License

[MIT](https://github.com/stevenengland/pngx-sdk/blob/main/LICENSE)
