# pngx conventions

What holds for all commands: flags, settings, the stored login, the JSON object,
errors with exit codes and warnings. The commands are in the [reference](reference.md).

## Flags

A flag that takes one value counts only once, in every command. A second one is a
usage error, and nothing is sent. The [reference](reference.md) says which flags
can be repeated.

## Settings

Each setting comes from the first place that has it:

1. The flag.
2. The environment variable. An empty variable counts as unset.
3. `config.toml`.
4. The default.

For the address and the token the stored login fills a gap. Its address counts
when no flag, variable or `config.toml` names one. Its token counts when
`PNGX_TOKEN` is not set.

| Key in `config.toml` | Variable | Flag | Default |
|---|---|---|---|
| `url` | `PNGX_URL` | `--url` | none |
| `timeout` | `PNGX_TIMEOUT` | `--timeout` | 30 seconds |
| `page_size` | `PNGX_PAGE_SIZE` | `--page-size` | 20 |
| `require_encryption` | `PNGX_REQUIRE_ENCRYPTION` | `--require-encryption` | `false` |
| `sparse_text_limit` | `PNGX_SPARSE_TEXT_LIMIT` | `--sparse-text-limit` | 750 |

The timeout counts for each phase of a request: connecting, sending and
receiving. `page_size` is the number of documents on a page of `search`.
`sparse_text_limit` is the number of characters per page below which `show --text`
warns. It is a whole number, and 0 switches the warning off. `require_encryption` is
`true` or `false` and concerns [`auth login`](#the-stored-login) only. Its flag takes no
value. To switch the setting off for one run, set the variable to `false`. A command that
talks to the server refuses a wrong value of any setting, also of one it does not use.

The token comes from `PNGX_TOKEN` or from the stored login. It has no flag and
no place in `config.toml`. A file with a token key is refused.

`config.toml` stands in the settings directory. `pngx` only reads it. The
directory is:

1. `PNGX_CONFIG_DIR`, when it is set.
2. On Windows, `%APPDATA%\pngx`.
3. Elsewhere, `$XDG_CONFIG_HOME/pngx`, otherwise `~/.config/pngx`.

An address starts with `http://` or `https://`. It holds no user name, no
password, no `?` and no `#`. A host that ends in a number has to be an IP
address. A host has no empty part between two dots.

`PNGX_TOKEN` belongs to `PNGX_URL`. Without that variable it belongs to the
address in `config.toml`, and to `--url` only when neither of them names one.
When `--url` names another server than the one the token belongs to, `pngx` stops
before any request with `not_configured`. To use another server, set `PNGX_URL`
next to `PNGX_TOKEN`. `PNGX_TOKEN` wins over the stored token. It is never sent to
an address that only the stored login names. `auth login --url` is not affected,
because it reads a token of its own.

The stored token goes to its own server only. When a flag, variable or
`config.toml` names another server, `pngx` stops before any request. Addresses
are compared without regard to the case of scheme and host, a default port or a
trailing slash. Redirects are not followed.

## The stored login

`auth login` writes `credentials.json` into the settings directory. The
directory gets mode 0700 and the file mode 0600. This also applies to a
directory that `PNGX_CONFIG_DIR` names. A new login replaces the file in one
step.

On Windows `pngx` sets no permissions. There the access rights of the user's
profile directory apply.

`auth login` encrypts the token when it has a key. It takes the first source that
has one:

1. `PNGX_MASTER_PASSWORD`, used exactly as it is set. An empty variable counts as
   unset. It has no flag and no place in `config.toml`.
2. The keyring of the system: the macOS Keychain, the Windows Credential Manager, or
   the Secret Service or KWallet on Linux. Other plugins of the Python library
   `keyring` are not used. Every login makes a random key of its own there, under a
   name that starts with `pngx-`.

Without a key the token is stored unencrypted, and `auth login` gives the warning
`unencrypted_login`. Whoever can read such a file has the token. A keyring that is
missing, locked, broken or does not keep a new key counts as no source. `pngx` waits 30
seconds for an answer of the keyring.

An encrypted login is never replaced by an unencrypted one. The same holds for a file that
is damaged or cannot be read, because it may be encrypted. Without a key, `auth login` then
ends with `not_configured` and leaves the file as it was. It does so before it asks for the
token. Unlock the keyring or set `PNGX_MASTER_PASSWORD`. To store the token without
encryption, run `pngx auth logout` first.

With `require_encryption`, `auth login` never stores a token unencrypted. Without a key it
ends with `not_configured`. It does so before it reads the token and before any request,
and writes nothing. Unlock the keyring or set `PNGX_MASTER_PASSWORD`. The setting concerns
only the writing of a login. A login that is already stored unencrypted keeps working, and
`pngx` does not rewrite it. The setting guards against mistakes. Whoever can edit
`config.toml` can switch it off.

`auth login` and `auth logout` change the file one run at a time. They lock the file
`credentials.lock` next to it, which is empty and stays there. A run that waits ten seconds
for the lock, or that cannot lock the file, ends with `local_file` and changes nothing.
The lock file may be deleted when no other run is active.
Other commands never wait for it.

A master password takes 64 MiB of memory. A machine that cannot use the password gives
`not_configured`, and the token is not stored.

The file says which source has its key. A login that was stored with the master
password needs that variable in every run that uses it. A new login without the variable
takes a key from the keyring. Without the right key the run ends with `not_configured`
before any request. The way out is to provide the key. When the key is lost, run
`pngx auth logout` and then `pngx auth login`. The server address in the file is
readable, but a changed one is refused as well.

An unencrypted file from an earlier version keeps working. The next `auth login`
encrypts it. The encryption protects the token in backups and on a lost disk. It does
not protect it from a program that runs under the account of the user.

A new login deletes the key of the login it replaces, and `auth logout` deletes the key
with the file. The key goes only when it opens that login. Neither command fails when the
keyring does not delete the key. Such a key opens nothing without the file.

A new login or a logout does not make old copies of the file useless, such as those in a
backup:

- A copy with a key from the keyring opens nothing once the key is deleted. It still opens
  when that failed, or when a copy of the keyring has the key.
- A copy with a master password still opens with that password.
- A copy of an unencrypted file shows the token.

To invalidate every copy, remove the token in Paperless-ngx.

A run needs the file only when the variables, flags and `config.toml` do not
give it everything. It then refuses a file that other users can read, and names
the command that repairs it. It refuses a damaged file and one that it cannot
read, and says what to do. A file over 64 KiB and a named pipe count as damaged. A
directory, a socket and a link that leads nowhere count as a file that cannot be read. With the address and the token in variables, a run never asks the keyring.

## JSON format

With `--json` a run prints one JSON object on stdout.

| Key | Value |
|---|---|
| `ok` | `true` or `false` |
| `error` | Only when `ok` is `false` |
| `applied` | Only for a command that changes the archive. `false` means that the run wrote nothing. `true` means that it wrote something or may have done so. For `upload --follow`, it is about the file of that task. |
| `total` | For `search`, all matching documents. Otherwise the number of entries in `items`. |
| `next_page` | For `search`, the next page or `null`. Otherwise `null`. |
| `items` | The data |
| `warnings` | A list of warnings, often empty |

A failed run keeps these keys. `items` holds what is known, and is empty
otherwise. A [`download`](reference.md#download) of several documents lists every
id. A failed item there has an `error` and no `outcome`.

```json
{
  "ok": false,
  "error": {
    "code": "unauthenticated",
    "message": "The server rejected the API token.",
    "retry": false
  },
  "total": 1,
  "next_page": null,
  "items": [
    {
      "url": "https://paperless.example.com",
      "url_source": "environment",
      "token_source": "environment",
      "login_file": "/home/user/.config/pngx/credentials.json",
      "login_encrypted": null,
      "key_source": null,
      "token_accepted": false
    }
  ],
  "warnings": []
}
```

### Changes

An item of a command that changes something has `outcome` and `changes`. Each
change has `field`, `before` and `after`. Only a custom field can lack one of the
two, see [`edit`](reference.md#edit). An item of `edit` that is `failed` or
`unconfirmed` also has an `error` of its own.

Every dry run says on stderr that nothing was written, also when it ends with an
error.

| Outcome | Meaning |
|---|---|
| `planned` | A dry run. Nothing was written. |
| `unchanged` | The document already is as asked. Nothing was sent for it. |
| `created` | The entry exists now, and `id` names it |
| `changed` | The document shows the change |
| `failed` | The change was not made, or only a part of it. For `edit`, `changes` lists that part. For `upload`, `applied` says whether the document may be stored. |
| `unconfirmed` | The change was sent, and nobody knows what became of it. `changes` is the plan. |

`unconfirmed` also stands in the output of a run that was stopped while the
server was working. A usage error that is found before the command starts has
no `applied`. Nothing was sent then.

JSON holds real characters, such as umlauts. When stdout cannot show one of
them, the whole object uses JSON escapes. Both forms parse to the same object.
The table then shows a backslash escape.

## Errors and exit codes

An `error` has `code`, `message` and `retry`. An error about a name also has
`candidates` or `existing`, each with `id` and `name`. For a document, `name` is its
title, or empty when it is not known. Decide by `code`. The
message may change. Without `--json` the error goes to stderr as
`Error (code): message`. An unknown command or option prints the usage line and
the reason instead.

| Exit | Code | Meaning | Retry |
|---|---|---|---|
| 1 | `internal_error` | Unexpected failure in `pngx` | no |
| 2 | `usage` | Wrong use of the command, or a refused flag | no |
| 2 | `not_configured` | A setting is missing or refused | no |
| 3 | `not_found` | The document or its file does not exist, or the token may not see it | no |
| 4 | `invalid_request` | The server refused a value, or the page does not exist | no |
| 4 | `invalid_value` | `pngx` refused a value before sending it | no |
| 5 | `server_error` | The server failed | yes |
| 8 | `unreachable` | No connection, or no answer in time | yes |
| 9 | `unexpected_response` | The answer does not look like Paperless-ngx | no |
| 12 | `unauthenticated` | The token was rejected | no |
| 13 | `forbidden` | The token lacks a permission | no |
| 14 | `incompatible_server` | The server version does not fit | no |
| 15 | `unknown_name` | No entry has this name or id. `candidates` lists the closest ones | no |
| 15 | `ambiguous_name` | Several entries fit. `candidates` lists them. Use `id:N` | no |
| 16 | `already_exists` | An entry has exactly this name, or a document has the same file. `existing` names it | no |
| 17 | `similar_exists` | A similar name exists. `candidates` lists them | no |
| 18 | `unconfirmed` | The change was sent and may have been made. Look before you try again | no |
| 19 | `processing_failed` | The server could not process the file. The message has its reason | no |
| 20 | `partial_failure` | Some documents succeeded, others failed. `items` has the result of each | no |
| 21 | `local_file` | A local file is missing, unreadable, locked or in the way | no |
| 22 | `unreadable_pdf` | The file of the document cannot be read by page. The message says why | no |
| 130 | `interrupted` | Stopped with Ctrl-C | no |

Exit code 0 means success.

A text that `pngx` would send has to be valid UTF-8, such as a title, the name of
a new entry, a value or a search word. Another one gives `invalid_value` before any
request. A name that is only looked up, as after `--tag` or `--correspondent`, is
never sent. It gives `unknown_name`.

A file that `pngx` reads as a setting gives exit code 2 when it is refused. A
file that `pngx` has to write or delete gives exit code 21 when that fails.

## Warnings

A warning has `code` and `message`. It goes to stderr and into `warnings`. It
never changes the exit code.

| Code | Meaning |
|---|---|
| `unknown_setting` | `config.toml` has a key that `pngx` does not know |
| `unencrypted_token` | The token goes over `http://` to another machine |
| `unencrypted_login` | The token was stored without encryption, because there is no key |
| `unconfirmed_token` | The server answered without confirming the token |
| `token_stays_valid` | The login was removed, but the token still works on the server |
| `token_variable_set` | `PNGX_TOKEN` is set and wins over a stored login |
| `duplicate_stored` | The server stored the file next to a document that has the same one |
| `unread_document` | The document was created, but its metadata could not be read. `changes` is the plan, or only the file with `--follow`. |
| `unreadable_name` | The token may not read a name. The id stands for it. |
| `sparse_text` | The document has little text for its number of pages, so text may be missing. Look at the file. |
| `pages_without_text` | The PDF has no text on the pages that the message names. Look at them in the file. |
