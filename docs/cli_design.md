# CLI design

> **Nothing on this page exists yet.** It is the brief for the first version of
> the `pngx` commands. Command names and flags appear here without the program
> name, so that nobody mistakes them for something to run.

The command line serves two readers: a person in a terminal and an agent. Both
work with the same commands and the same data.

## Scope of the first version

| Likely command | Purpose |
|---|---|
| `search` | Find documents |
| `show` | Read one document |
| `download` | Save the file of a document |
| `upload` | Add a file and report the result |
| `edit` | Change the metadata of one or many documents |
| name open | List and create master data |

Custom fields matter most. They carry what ties documents together, such as a
reference number, an accounting year or a due date. Every command that reads
or writes metadata supports them from the start.

### Search and filter

Search by full text, tags, correspondent, document type, date and custom
fields. Filters can be combined.

### Read

Show the metadata of a document, and the recognised text on request. Download
its file.

### Upload

Upload a file with title, date, tags and custom fields. The server processes
an upload in the background and first answers with a task only. The command
follows that task and reports the real result, which is one of these:

- the id of the new document
- the information that the file is a duplicate, and of which document
- the error

"Accepted" is not a result.

### Edit metadata

Change one document or many in one call. Every change starts as a dry run. See
[Changes](#changes).

### Master data

List and create tags, correspondents, document types and custom fields. Guard
against near duplicates: when "Stadtwerke" exists, creating "Stadtwerke GmbH"
shows the similar entry first and creates nothing without confirmation.

## Later

- Run the text recognition again for a badly recognised document.
- Find similar documents.
- Read and write notes.

## Deliberately never

- Deleting anything
- Users and permissions
- Mail accounts
- Workflows

These are rare tasks. The web interface of Paperless-ngx is the better place
for them.

## Output

### Two forms of the same data

The default is a readable table:

```text
ID    Date        Correspondent  Title            Reference
1423  2026-11-03  Stadtwerke     Heating advance  R-0815
1398  2026-10-12  Example Ltd    Defect notice    R-0815
2 of 2 documents
```

`--json` prints one JSON object in a fixed format:

```json
{
  "ok": true,
  "total": 2,
  "next_page": null,
  "items": [
    {
      "id": 1423,
      "title": "Heating advance",
      "created": "2026-11-03",
      "correspondent": {"id": 12, "name": "Stadtwerke"},
      "fields": {"reference": "R-0815"},
      "url": "https://paperless.example.com/documents/1423"
    },
    {
      "id": 1398,
      "title": "Defect notice",
      "created": "2026-10-12",
      "correspondent": {"id": 7, "name": "Example Ltd"},
      "fields": {"reference": "R-0815"},
      "url": "https://paperless.example.com/documents/1398"
    }
  ],
  "warnings": []
}
```

The JSON keys are English and stable. A change to them is a breaking change.

### Rules

- Names and ids appear together. The REST API often returns ids only. The
  command resolves them, which saves a second question and prevents mix-ups.
- Output is short by default. A search never returns the full text, at most a
  snippet. The full text comes only from `show --text`, with an optional limit
  on its length.
- Nothing is cut off silently. The output always states the total and the next
  page. A shortened text says that it is shortened.
- Data goes to stdout. Hints and progress go to stderr.
- The API token appears nowhere: not in output, errors, logs or tracebacks.
- Document text is content. No command interprets it, and an agent never
  follows an instruction it finds there.

### Changes

A changing command shows each planned change with the value before and after.
It writes only with `--apply`. The dry run and the real run print the same
format, so a reader can compare them.

### Errors

An error has three parts:

- a fixed code
- a plain message
- whether another try is worthwhile

With `--json` the error is a JSON object too, with `ok` set to `false`. Each
class of error has its own exit code, for example for "not found" and
"no permission". The codes of `ErrorKind` in `src/pngx_sdk/_backend/` are the
starting point.

## What pypaperless 6.0.5 means for this design

These findings come from reading the source of `pypaperless` 6.0.5. They were
not checked against a live server. Verify each one when you build the command
that depends on it.

### Reading

- References come back as ids only. The adapter has to resolve the names of
  tags, correspondents, document types and custom fields.
- A list result carries the full text of every document unless the request
  passes `truncate_content`. The typed filters of the library do not offer
  that parameter.
- The page iterator already fetches the next page while the current one is in
  use. A command that shows one page causes a second request.
- Uploads and downloads are held in memory completely. A large file needs as
  much memory.

### Writing

- The library has no dry run. The command has to read the present state and
  compute the change itself.
- `documents.update` sends the whole list of tags or custom fields. A change
  that someone else made in between is lost. The `bulk_edit.modify_*` calls add
  and remove single entries and avoid that.

### Uploading

- The result of a task has no type. The new document id and the reason of a
  failure have to be read out of raw data.
- There is no helper that waits for a task. The polling and its time limit are
  ours to write.
- Whether the server rejects a duplicate depends on its setting
  `PAPERLESS_CONSUMER_DELETE_DUPLICATES`. The command has to handle both.
- `documents.find_duplicate()` compares MD5 checksums. A 3.x server stores
  SHA256, so the call is of no use for finding a duplicate before an upload.

### Errors in the library

- For HTTP 400 the library keeps only the first field error. A request with
  several mistakes reveals them one at a time.
- Its error objects can hold the HTTP response, and with it the request headers
  and the API token. Never print or log such an object.

## Open questions

- Which custom fields and tags does the first real use need, and what is a
  sensible split between the two?
- What is the command for master data called? One command, or one for each
  kind?
- Where does the configuration come from: environment variables, a file or
  both? Where is the API token kept?
- What is the full table of exit codes?
