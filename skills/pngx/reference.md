# pngx reference

This file lists every command that works today, with its flags, settings,
JSON format and exit codes.

## Commands

### `auth status`

It shows which server and which login are in use. It asks the server whether
it accepts the token. It changes nothing.

| Flag | Meaning | Variable |
|---|---|---|
| `--url ADDRESS` | Address of the server | `PNGX_URL` |
| `--timeout SECONDS` | Seconds to wait for the server | `PNGX_TIMEOUT` |
| `--json` | Print one JSON object instead of text | none |

```bash
pngx auth status
pngx auth status --url https://paperless.example.com --json
```

No flag takes the token.

The table looks like this:

```text
Setting     Value                                     Source
Address     https://paperless.example.com             environment
Token       accepted                                  environment
Login file  /home/user/.config/pngx/credentials.json
```

The same run with `--json`:

```json
{
  "ok": true,
  "total": 1,
  "next_page": null,
  "items": [
    {
      "url": "https://paperless.example.com",
      "url_source": "environment",
      "token_source": "environment",
      "login_file": "/home/user/.config/pngx/credentials.json",
      "token_accepted": true
    }
  ],
  "warnings": []
}
```

The item has these keys:

| Key | Value |
|---|---|
| `url` | Address in use, or `null` when there is no usable one |
| `url_source` | `flag`, `environment`, `config_file` or `null` |
| `token_source` | `environment` or `null` |
| `login_file` | Where a stored login belongs. The file need not exist. |
| `token_accepted` | `true`, `false` after a rejection, `null` when nobody knows |

No command writes or reads `login_file` yet. Logging in with `auth login` is
planned and does not exist.

## Settings

Each setting comes from the first place that has it:

1. The flag.
2. The environment variable. An empty variable counts as unset.
3. `config.toml`.
4. The default.

| Key in `config.toml` | Variable | Flag | Default |
|---|---|---|---|
| `url` | `PNGX_URL` | `--url` | none |
| `timeout` | `PNGX_TIMEOUT` | `--timeout` | 30 seconds |
| `page_size` | `PNGX_PAGE_SIZE` | none yet | 20 |

The timeout counts for each phase of a request: connecting, sending and
receiving. No command shows a list yet, so `page_size` is only checked.

The token comes from `PNGX_TOKEN` only. It has no flag and no place in
`config.toml`. A file with a token key is refused.

`config.toml` stands in the settings directory. `pngx` only reads it. The
directory is:

1. `PNGX_CONFIG_DIR`, when it is set.
2. On Windows, `%APPDATA%\pngx`.
3. Elsewhere, `$XDG_CONFIG_HOME/pngx`, otherwise `~/.config/pngx`.

An address starts with `http://` or `https://`. It holds no user name, no
password, no `?` and no `#`.

`PNGX_TOKEN` belongs to `PNGX_URL`. Without that variable it belongs to
`--url` or to the address in `config.toml`. When `--url` names another server
than `PNGX_URL`, `pngx` stops before any request. Redirects are not followed.

## JSON format

With `--json` a run prints one JSON object on stdout.

| Key | Value |
|---|---|
| `ok` | `true` or `false` |
| `error` | Only when `ok` is `false` |
| `total` | Number of entries in `items` for `auth status` |
| `next_page` | `null` for `auth status` |
| `items` | The data |
| `warnings` | A list of warnings, often empty |

A failed run keeps these keys. `items` holds what is known, and is empty
otherwise.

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
      "token_accepted": false
    }
  ],
  "warnings": []
}
```

JSON holds real characters, such as umlauts. When stdout cannot show one of
them, the whole object uses JSON escapes. Both forms parse to the same object.
The table then shows a backslash escape.

## Errors and exit codes

An `error` has `code`, `message` and `retry`. Decide by `code`. The message
may change. Without `--json` the error goes to stderr as
`Error (code): message`. An unknown command or option prints the usage line and
the reason instead.

| Exit | Code | Meaning | Retry |
|---|---|---|---|
| 1 | `internal_error` | Unexpected failure in `pngx` | no |
| 2 | `usage` | Wrong use of the command, or a refused flag | no |
| 2 | `not_configured` | A setting is missing or refused | no |
| 5 | `server_error` | The server failed | yes |
| 8 | `unreachable` | No connection, or no answer in time | yes |
| 9 | `unexpected_response` | The answer does not look like Paperless-ngx | no |
| 12 | `unauthenticated` | The token was rejected | no |
| 13 | `forbidden` | The token lacks a permission | no |
| 14 | `incompatible_server` | The server version does not fit | no |
| 21 | `local_file` | A local file is missing, unreadable or in the way | no |
| 130 | `interrupted` | Stopped with Ctrl-C | no |

Exit code 0 means success.

## Warnings

A warning has `code` and `message`. It goes to stderr and into `warnings`. It
never changes the exit code.

| Code | Meaning |
|---|---|
| `unknown_setting` | `config.toml` has a key that `pngx` does not know |
| `unencrypted_token` | The token goes over `http://` to another machine |
| `unconfirmed_token` | The server answered without confirming the token |
