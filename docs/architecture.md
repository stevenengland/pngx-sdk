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
| `_cli/_app.py` | Root of the command line. `run_cli` is what the `pngx` script calls, and the one place that turns a failure into output and an exit code. |
| `_cli/_options.py` | The options that several commands share. |
| `_cli/_command_options.py` | `CommandWithOptions`, for a command that takes its options as one dataclass. |
| `_cli/_search/` | The `search` command, its options, the way from its filter options to ids, and its result in both output forms. |
| `_cli/_search/_condition_input.py` | From `--where` to a condition on a custom field. |
| `_cli/_show/` | The `show` command, its options, its output, the excerpt of the recognised text and the check for sparse text. `read_by_page` gets the text by page and warns about pages without text, and `PagesExcerpt` shows it. |
| `_cli/_edit/` | The `edit` command. `EditRun` sends the steps and reads back, `EditedDocument` knows what became of one document, and `TagStep`, `FieldStep` and `PropertyStep` are the parts of a change. |
| `_cli/_upload/` | The `upload` command. `LocalFile` is the copy that is checked and sent, `UploadRun` sends it or takes up a task, `FollowedTask` asks for the task, and `TaskReport` shows the result. |
| `_cli/_download/` | The `download` command, its options, the safe file name and the writing of the file. `Destination` decides where a file goes, `DownloadRun` saves several documents, and `DownloadedDocument` is the result for one. |
| `_cli/_master_data/` | `Catalogue` holds one `EntryLookup` for each kind, from ids and from names to entries. `label_of` is an entry as text. |
| `_cli/_master_data/_groups.py`, `_listing.py`, `_list_*.py`, `_create_*.py`, `_creation.py`, `_noun.py` | The groups `tags`, `correspondents`, `document-types` and `custom-fields` with their `list` and `create` commands. |
| `_cli/_master_data/_name_lookup.py` | The one way from what a user wrote to an entry. |
| `_cli/_master_data/_name_check.py`, `_similar_names.py` | Whether a new name may join the existing ones. |
| `_cli/_master_data/_field_input.py`, `_field_assignment.py`, `_option_lookup.py` | From what a user wrote to the value of a custom field. |
| `_cli/_master_data/_tag_tree.py` | Which tag stands above which. |
| `_cli/_master_data/_repeated_entry.py` | Refuses an entry that a command names twice. |
| `_cli/_text_input.py`, `_date_input.py` | A short text and a date that a user gave. |
| `_cli/_single_value.py` | Refuses a second value for an option that counts once. |
| `_cli/_changes/` | A changed item, its outcome, and the one renderer for the dry run and the real run. |
| `_cli/_changes/_document_names.py`, `_custom_field_change.py` | The names behind the ids of documents, and their metadata as a change shows it. `show` uses the first, `edit` and `upload` use both. |
| `_cli/_changes/_batch_failure.py`, `_wait.py` | How a run that changed several entries ends, and the waiting for the server. |
| `_cli/_changes/_common_reason.py` | The one reason behind a run in which nothing succeeded. `edit` and `download` use it. |
| `_cli/_auth/` | The `auth` group: the `login`, `status` and `logout` commands, what `login` asks, and the one request to the server. |
| `_cli/_settings/` | Flags, environment and `config.toml`, the settings directory, the stored login, and the binding of a token to its server. |
| `_cli/_settings/_credentials_file.py` | `CredentialsFile`, which looks at the stored login, starts its replacement and deletes it together with its key. |
| `_cli/_settings/_login_replacement.py` | `LoginReplacement`, the way of a new login into the file: the key first, the change under the lock, and the key taken back when nothing was stored. |
| `_cli/_settings/_replacement_policy.py` | `ReplacementPolicy`, the one place that says when a login may be stored in the clear. It knows the stored login and whether encryption is required. |
| `_cli/_settings/_login_lock.py` | The lock that lets one run at a time change the login, on every system. |
| `_cli/_settings/_stored_login.py`, `_stored_state.py` | `StoredLogin`, one look at the file, and what it shows without a key. |
| `_cli/_settings/_login_snapshot.py` | `LoginSnapshot`, the one look and the one unlocking of a run. |
| `_cli/_settings/_private_file.py`, `_private_text.py` | `PrivateFile`, which reads a small regular file with its access rights through one opening, and replaces it in one step. |
| `_cli/_settings/_login_entries.py` | The format of `credentials.json`, with and without encryption. |
| `_cli/_output/` | The run report, the table, the error object, the warning codes, the exit code table and the removal of control characters. |
| `_cli/_output/_field_cell.py` | The value of a custom field as a table shows it. |
| `_cli/_cli_failure.py` | `CliFailure`, the error for a failure that no server answered. |
| `_cli/_explain_forbidden.py` | Says what a missing right means for the run. |
| `_cli/_cli_error_code.py` | `CliErrorCode`: the reasons of a failure that no server answered. |
| `_cli/_version.py` | The `--version` report. |
| `_backend/_port.py` | The `Backend` protocol: `server_info` and the ports `documents`, `master_data` and `uploads`. |
| `_backend/_documents_port.py`, `_master_data_port.py`, `_uploads_port.py` | The operations on documents, on master data and for adding a file. |
| `_backend/_document_query.py`, `_document_filters.py`, `_document_page.py`, `_found_document.py`, `_field_value.py` | What a search asks for and what it returns. |
| `_backend/_field_condition.py`, `_field_comparison.py` | What the value of a custom field has to be. |
| `_backend/_amount_currency.py` | Which currency an amount has, for the input and for the adapter. |
| `_backend/_document.py`, `_document_file.py` | One document with everything that describes it, and its file. |
| `_backend/_document_state.py`, `_document_properties.py` | What of a document can be changed, and new values for it. |
| `_backend/_new_document.py`, `_upload_task.py`, `_task_state.py` | What the archive is told about a file, and what its task says. |
| `_backend/_added_document.py`, `_document_copy.py` | A document right after its upload, and other documents with the same file. |
| `_backend/_master_data_entry.py`, `_custom_field.py`, `_entry_kind.py` | An entry of the master data, a custom field with the labels of its options, and the kinds that are a plain name. |
| `_backend/_new_entry.py`, `_new_custom_field.py`, `_custom_field_type.py` | What a new entry of the master data needs, and the types of a custom field. |
| `_backend/_connection.py` | `Connection`: server address, API token and time limit. The token stays out of `repr`. |
| `_backend/_server_info.py` | `ServerInfo`: the versions a server reports. |
| `_backend/_backend_error.py` | `BackendError`, the one error a backend raises. |
| `_backend/_error_kind.py` | `ErrorKind`: the stable reason of a failure, and whether a retry may help. |
| `_backends/_factory.py` | `open_backend`, the one place that chooses the backend. |
| `_backends/_pypaperless/` | The adapter for `pypaperless`. |
| `_backends/_pypaperless/_adapter.py` | Opens the client and offers the ports. |
| `_backends/_pypaperless/_documents.py`, `_master_data.py`, `_uploads.py` | The operations of the three ports. |
| `_backends/_pypaperless/_editable_documents.py` | The operations that change documents, and what they need to read. |
| `_backends/_pypaperless/_search_request.py` | The parameters of a search, and which of them a server takes together. |
| `_backends/_pypaperless/_custom_field_query.py` | Writes the conditions on custom fields in the query language of the server, and knows its limit. |
| `_backends/_pypaperless/_answer_reader.py`, `*_answer.py` | Send one request and check each answer against a dataclass. |
| `_backends/_pypaperless/_change_request.py` | `send_change` and its two halves, the one way to write. It says whether a failed change may have been made. |
| `_backends/_pypaperless/_upload_form.py`, `_file_refusal.py`, `_upload_rights.py` | The form that is read in portions, why the server does not take a file, and the rights that an upload needs. |
| `_backends/_pypaperless/_file_answer.py` | Takes the name and the bytes of a file out of an answer. |
| `_backends/_pypaperless/_error_translation.py` | Turns a library error into a `BackendError`. |
| `_pdf/_read_pages.py` | `read_pages`, from the bytes of a PDF to the text of its pages. Turns every failure into a `PdfError`. |
| `_pdf/_pdf_text.py`, `_pdf_page.py` | What was read: the number of pages, and the number and the text of each. |
| `_pdf/_pdf_error.py` | `PdfError`, the one error that leaves the package. |
| `_pdf/_dropped_forms.py` | `DroppedForms`, which hears from the log of `pypdf` that it left a form object out of a page. |
| `_pdf/_page_reader.py` | `PageReader`, which reads one page after the other and refuses a page that is damaged or too much. |
| `_pdf/_drawn_page.py` | `DrawnPage`, which follows what `pypdf` draws of a page and looks at each form object and font before `pypdf` uses it. |
| `_pdf/_page_parts.py` | `PageParts`, which counts the streams and fonts behind the text and knows the damaged ones, each looked at once per read. |
| `_pdf/_entries.py` | Looks up what the objects of a file refer to. |
| `_pdf/_counting_reader.py` | `CountingReader`, the reader of `pypdf` with a count of the streams that hold the structure of a file. |
| `_pdf/_unpacked_bytes.py` | `UnpackedBytes`, which ends a read that unpacks more than any real document holds. |
| `_pdf/_text_budget.py` | `TextBudget`, which ends a read that collects more text than any real document holds. |
| `_pdf/_stored_content.py` | `is_stored_whole`, which compares a compressed stream with its checksum. |
| `_pdf/_filter_chain.py` | `FilterChain`, which takes a stream with several filters apart, so that each step can be counted and checked. |
| `_pdf/_read_limits.py` | `ReadLimits`, the limits of time, memory and unpacked bytes for one read. |
| `_pdf/_resource_limit.py` | `run_within`, the limit of time and memory around the whole read. |
| `_encryption/_secret_box.py` | `SecretBox`, which encrypts a secret together with the readable entries of its file, and decrypts it. It chooses the source of the key. |
| `_encryption/_sealed_entries.py`, `_sealing_key.py` | What the entries of an encrypted secret have to be, and a key that was made for a new one. |
| `_encryption/_password_key.py` | From the master password to a key, with Argon2id. |
| `_encryption/_keyring_keys.py` | `KeyringKeys`, which takes every failure of the keyring, and a wait that is too long, for a missing key. |
| `_encryption/_system_keyring.py` | The random keys in the keyring of the system, one for every login, and the backends of the library that count. Loaded only when a run needs it. |
| `_encryption/_key_source.py`, `_secret_box_error.py` | The sources of a key, and `SecretBoxError`, the one error that leaves the package. |

## Direction of dependencies

```text
_cli ──> _backends/_factory ──> _backends/_pypaperless ──> pypaperless, httpx
  │  │                                    │
  │  └───────────> _backend <─────────────┘
  ├──> _pdf ──> pypdf
  └──> _encryption ──> cryptography, keyring
```

- `_cli` uses the types and the protocol of `_backend`. It gets an open
  backend from the factory. It never names a library.
- `_backend` imports nothing from the other packages.
- `_backends/_pypaperless` is the only code that imports `pypaperless`,
  `httpx` or `pydantic`. None of their types or errors leaves it.
- `_pdf` is the only code that imports `pypdf`. It imports nothing else of `pngx_sdk`.
  `_cli` calls it with the bytes of a file. It is no operation of the backend, because
  reading a PDF is no request to the server. A replacement for `pypaperless` does not
  have to rebuild it.
- `_encryption` is the only code that imports `cryptography` and `keyring`. It imports
  nothing else of `pngx_sdk`. `_cli/_settings` calls it with the token and the entries of
  the file.

The tests in `tests/architecture/` hold these rules.

## Flow of a command

```text
command ──> load_settings ──> Settings.connection() ──> open_backend ──> Backend
   │                              │        │                              │
   │                              │        └──> LoginLookup               │
   │                              └── check() and connection_with()       │
   └──> RunReport.show() <─────────────────── result ─────────────────────┘
                │
run_cli ────────┴──> table or JSON on stdout, exit code
```

`search` also passes the backend to the catalogue, which stands between the
backend and the output:

```text
search_command ──> Catalogue.custom_fields.by_name() ──> backend.master_data
               ──> look_up_filters() ──> Catalogue ──> backend.master_data
               ──> backend.documents.search()
               ──> Catalogue.correspondents.by_id() ──> backend.master_data
               ──> SearchResult ──> RunReport.show()
```

The backend returns ids and the lists of master data. The catalogue turns ids
into names and names into entries. It loads each kind once per run, and only the
kinds the run needs.

`DocumentQuery` holds the text, the expression after `--query`, the page and the
`DocumentFilters`. The filters hold ids, dates and conditions on custom fields. A
condition holds the definition of its field, because the adapter needs the type to
ask for an empty value. The server answers an id that nobody has with an empty list, so
`look_up_filters` checks every name before the search.

The server parameters behind the search text and the expression stand in two
constants in `_search_request.py`, next to the first server version that takes
both.

`show` reads one document and then asks the catalogue for the names behind its
ids. With `--text`, it compares the length of the text with the number of pages.
With `--by-page`, it does not ask for the text. It downloads the file and hands its bytes to
`read_pages`. The read runs in a daemon thread, because nothing can interrupt the library.
At the limit, the run ends with an error and the thread ends with the process.
`download` asks for each file and writes it before it asks for the next.
The adapter reads the document before it asks for the file.

A command with more than five parameters declares its options as one dataclass
and registers it with `CommandWithOptions`. `search`, `show`, `download`, `edit`, `upload` and the
commands of the master data do that.

A command follows these steps:

1. It takes the report that `run_cli` made and calls `load_settings`.
2. It asks `Settings.connection()` for the way to the server. This is the only
   way for a command to the token in use. It checks the settings and refuses
   before any request.
3. It opens the backend and calls `report.show` with what it knows.
4. It calls `report.print_success`.

`Settings.connection()` calls `Settings.check()`, takes the login from
`LoginLookup` and builds the connection with `Settings.connection_with()`.
`LoginLookup` binds the token to its server. It reads the stored login only
when the environment leaves a gap. A run without that gap therefore never asks the
keyring.

`auth login` brings a login of its own, which is not stored yet. It is the only
caller of `Settings.connection_with()` from outside `Settings`. It follows this order:

1. It calls `Settings.check()` and checks that there is a place to get the token from.
2. `LoginReplacement` makes the key and asks the policy. Both can end the run.
3. It asks for the token, and the server has to confirm it.
4. `LoginReplacement.commit()` takes the lock, reads the stored login again, asks the
   policy again and replaces the file.
5. Without the lock, it deletes the key of the login that was replaced.

A run that ends before the fourth step is done takes the new key back, also after Ctrl-C.
Three things can still leave a key behind that opens nothing:

- The process is killed, or Ctrl-C comes while the keyring answers or the file is replaced.
- The keyring makes the key after the 30 seconds that `pngx` waits for it.
- The keyring refuses to delete the key.

`auth logout` takes the same lock around its look at the file and the deletion.

A command raises a failure and never prints one. `run_cli` prints the error
object next to whatever the report already holds. A failure that no server
answered is a `CliFailure`. `auth login` also raises `BackendError` with
`unexpected_response`, because there the reason is an answer of the server.

## Changes

A command that changes the archive builds a `ChangeReport` before it checks
anything. Every failure from then on says whether something was written. It then
follows this order:

1. It builds the planned item. A dry run shows it and ends here.
2. It shows the item as `unconfirmed`.
3. It sends the change.
4. It shows the result.

A run that stops between the second and the last step therefore never claims
that nothing happened. Every write of the adapter goes through
`_change_request.py`. It marks a `BackendError` with `may_have_written`, and `failure_of` is the one place
that turns it into `unconfirmed`.

`edit` changes many documents, so it shows them once at the end, also when it is
stopped halfway. Each `EditedDocument` learns of a step before the step is sent.

```text
options ──> steps ──> plan_documents ──> EditedDocument per id ──> dry run ends here
                                              │
              EditRun: send each step ──> read the states until they show it
                                              │
                                 EditView ──> ChangeReport.finish()
```

One test answers three questions: a step is settled when applying it to the
present state of a document changes nothing. Before sending, this means
`unchanged`. While waiting, it means that the change is visible. After a refusal,
it tells what is missing. A step only knows what the user asked for, so a change
that someone else makes in between is neither undone nor taken for a failure.

`ChangeReport.finish()` chooses the exit code of a run about several entries.
`wait_until` is the one function that waits. It takes its clock and its pause as
parameters.

`upload` sends one file and follows its task:

```text
FILE ──> copy_of() ──> names, rights, checksum ──> planned item ──> dry run ends here
                                                        │
                        ChangeReport.send(uploads.send()) ──> task id
                                                        │
   --follow TASK ──> unconfirmed item ────────> UploadRun ──> wait_until(is_settled)
                                                        │
                                   TaskReport ──> uploads.added() ──> created
                                              ──> failure_of_task() ──> exit code
```

The copy is made before anything is checked, so the checksum belongs to the bytes that
go out. `applied` follows the outcome and not the option. For a document that was
created and can be read, a run with `--follow` prints the same object as the run that
sent the file. Otherwise it only knows the file, because nobody keeps the plan.

A failed task counts as "nothing stored" only for the error `ConsumerError`, which the
server raises itself, and only when the message does not name the post-consume script.

## How the backend grows

The protocol holds only what a command uses. Today that is `server_info`,
`documents.search`, `documents.read`, `documents.download`, `documents.states`,
`documents.may_change`, `documents.modify_tags`, `documents.modify_fields`,
`documents.update`,
`master_data.entries`, `master_data.custom_fields`, `master_data.create`,
`master_data.create_custom_field`, `uploads.check_rights`, `uploads.find_copies`,
`uploads.send`, `uploads.task` and `uploads.added`. Each new command adds one slice, in one
change:

1. The operation in the `Backend` protocol or in one of its ports, with its own
   input and result types in `_backend`.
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
