# CLI design

> This page is the brief for the first version of the `pngx` commands, and all of
> them exist. It describes them with their settings, output and errors. What
> [comes later](#later) appears without a program name, so that nobody mistakes it
> for something to run.

The command line serves two readers: a person in a terminal and an agent. Both
work with the same commands and the same data.

## Scope of the first version

| Command | Purpose |
|---|---|
| `search` | Find documents |
| `show` | Read one document |
| `download` | Save the files of documents |
| `upload` | Add a file and report the result |
| `edit` | Change the metadata of one or many documents |
| `tags`, `correspondents`, `document-types`, `custom-fields` | List and create master data |
| `auth` | Log in, check the access to the server and log out |

Custom fields matter most. They carry what ties documents together, such as a
reference number, an accounting year or a due date. Every command that reads
or writes metadata supports them from the start.

### Search and filter

Search by full text, tags, correspondent, document type, date and custom
fields. Filters can be combined.

`pngx search` exists. It takes a text, shows one page at a time and adds custom
fields as columns with `--field`. `--tag`, `--correspondent` and
`--document-type` narrow it by a name or an id. A document must meet every
filter and the text. `--tag` can be repeated.

`--from` and `--to` narrow by the date of the document. `--where` takes a condition
on a custom field: a name, one of the signs `=`, `~`, `>=` and `<=`, and a value.
`--empty` finds documents without a value in a field. "Or" and "not" between
conditions do not exist, because `--query` covers them for text, tags and
correspondents.

`--query` hands its text to the query search of the server. That search has a
syntax and finds whole words. It depends on the language of the server: in German
"Rechnung" also finds "Rechnungen", in English it does not. The plain text finds
parts of words on every server, so it stays the default. Next to a text, `--query`
narrows and leaves the order to the text. Alone, it ranks. A query of dates only
ranks nothing. The server could sort it by date, but `pngx` would have to guess from
the query whether a word is in it, so it does not. A server older than 3.4 takes
a text or `--query`, not both.

The text finds documents whose title or recognised text holds every word. A part
of a longer word counts. It does not search the names of correspondents, types
and tags.

A name that fits no entry, or several, ends the run before the search. An empty
list therefore means that no document the token may see matches. A filter by an
upper tag also finds the documents of the tags below it, because the server gives
a document the upper tags as well. This was checked against 3.6.3.

These facts about conditions were checked against 3.6.3 too:

- A comparison of amounts ignores the currency, also `=`. When a condition names a
  currency, `--where` asks for the currency as well. Without one, amounts in every
  currency fit.
- An amount that holds an empty text counts as 0. `--where` leaves such documents
  out, and `--empty` finds them.
- "Not assigned", "no value" and "empty text" are three conditions. The server
  cannot compare a `url` field with an empty text. `--empty` asks for an address
  without a colon there.
- The server can look for one document in a list of links, but it misses links that
  came with an upload. So `~` does not take document links.
- The server allows 20 comparisons in one search.
- A wrong name in a query gives an empty list and no error.

### Read

Show the metadata of a document, and the recognised text on request. Download
its file.

`show` and `download` exist. `show` prints the metadata with names and
ids, and every custom field the document has. `--text` adds the recognised text
and `--max-chars` shortens it. `download` saves the archived version, or the
original when there is none. `--original` always takes the original. It never
replaces a file without `--overwrite`.

`show` names the number of pages. `show --text` warns when a document with
several pages has little text for that number. The warning is a guess. The check
runs only with `--text`, because plain `show` does not fetch private text. The
limit is 750 characters per page. In a trial on 3.6.3 with invented scans, 750
found 7 of the 11 documents that had lost text. It gave 7 false alarms among 18
complete ones. A full letter page has about 1590 characters. No limit finds a
dense contract that lost one of three pages without a warning about every full
letter.

`show --text --by-page` reads the text page by page from the PDF, so that an answer can name
the page of a quote. `--pages` limits it. The file is the one that `download` saves, so an
image works as soon as the server has made a PDF of it. The page number is the position in
the PDF and can differ from the printed one. The text can differ from the one the server
searches. A warning names the pages without text. This is a fact, where the check by length
is a guess, so the two never run together. The text of each page is indented, because a
document could imitate a page line.

Reading a PDF ends after 60 seconds, because a small crafted file can keep the library busy
for much longer. The limit covers the whole read, also the loading of the fonts. Such a file can
also fill the memory long before that. A read therefore ends when the file unpacks to more than
200,000,000 bytes, when the pages hold more than 10,000,000 characters of text, or when the read
takes more than about 1 GB of memory blocks. All three are far above any real document: the
largest files tried took 19 MB unpacked and a third of the blocks. One code, `unreadable_pdf`,
stands for every file that cannot be read by page.

The unpacked bytes are those behind the text of the chosen pages and those of the structure of
the file: its index and the streams that hold other objects. A form object counts when a chosen
page draws it. The tables of a font count when a chosen page or such a form only lists the
font, because `pypdf` loads them all. `pypdf` unpacks the structure by itself, so `--pages` does
not always help. Two things do not count. When the index is damaged, `pypdf` unpacks the
structure of the whole file once more to build a new one. It keeps nothing of that, so this costs
time and little memory. The other one is a font file that `pypdf` reads only when `fontTools` is
installed too. `pngx` does not install it.

`pypdf` also passes over a page that it cannot find, and the pages after it would get numbers
that are too low. A file with fewer pages than its page tree counts is therefore damaged.

`pypdf` repairs a damaged page as far as it can and says nothing, so a part of the text can be
gone. `pngx` therefore compares the compressed streams behind the text of each page with their
checksums: the content, everything that the page draws and that is no image, such as a form
object, which can hold a whole text layer, and the tables and font files that say which
characters the codes of the fonts it selects stand for. A page with a stream that does not fit
counts as unreadable. So does a page where `pypdf` leaves out a form object, because it cannot
read it or because the page draws more than 5000. Only its log tells that.

A merged document often has one list of form objects and fonts for all pages. Damage in a part
that no chosen page uses does not matter, so `--pages` can leave out the page that uses it. One
case remains. When `pypdf` cannot unpack a table at all, every page that lists the font is
unreadable.

A stream can go through several filters, such as a text encoding around the compression. Every
compressed step is checked then, and what each step unpacks to counts for the limit. `pypdf`
leaves out the last filters when only the first ones have settings. Such a page counts as
unreadable too.

In a trial with 1000 damaged variants of one page, this found every variant whose compressed
content was damaged. On intact files from Paperless-ngx, LibreOffice, Chrome and other programs
it gave no false alarm. A checksum that is missing at the end is accepted, because the text is
complete then. The check does not find damage from before the compression, damage in content
that is stored in another way, or damage in a compressed part that holds the structure of the
file. Such a page can lack a part of its text without a warning.

`download` takes one or more ids, saves every file it can and gives a result for
every id. With several ids, each file has the id of its document in its name, so
equal names do not collide. One id keeps the plain name.

### Upload

Upload a file with title, date, tags and custom fields. The server processes
an upload in the background and first answers with a task only. The command
follows that task and reports the real result, which is one of these:

- the id of the new document
- the information that the file is a duplicate, and of which document
- the error

"Accepted" is not a result.

`upload` exists. It takes one file and starts with a dry run. Before it sends
anything, it checks the file, the names, the values and the rights of the token. A
token that may not read tasks could never learn the result, so nothing is sent then.
It looks for the checksum of the file in the archive and stops when it finds a
document. `--allow-duplicate` skips that check.

With `--apply` it prints the task id at once and waits for up to 2 minutes. `--wait`
changes that time. `--follow` waits again for a task and sends nothing. The result
lists what the new document really has, because the server adds inbox tags, a date
from the text and matched entries by itself.

`applied` tells whether the archive has the file or may have it. That holds for
`--follow` as well, although another run sent the file.

A document link cannot be set with an upload. The server would write it on one side
only. `edit` writes both sides.

### Edit metadata

Change one document or many in one call. Every change starts as a dry run. See
[Changes](#changes).

`edit` exists. It takes ids and changes title, date, correspondent, type, tags
and custom fields. An unknown id or a wrong value stops the run before anything
is written. A document the token may not change fails, and the others are
changed. Tags and custom fields are added and removed one by one, so the change of
someone else survives. The dry run also shows the parents that the server adds
and the children that it removes.

### Master data

List and create tags, correspondents, document types and custom fields. Guard
against near duplicates: when "Stadtwerke" exists, creating "Stadtwerke GmbH"
shows the similar entry first and creates nothing without confirmation.

`pngx tags`, `pngx correspondents`, `pngx document-types` and
`pngx custom-fields` exist, each with `list` and `create`. Names are similar when
they differ only in spelling, spacing or legal form, when one holds the other as
whole words, or by a small typo. `--allow-similar` next to `--apply` creates the
entry anyway. A new tag, correspondent or document type is matched
automatically, as in the web interface.

## Settings

There are two files in one directory. `config.toml` belongs to the user, and
`pngx` only reads it. `credentials.json` belongs to `pngx` and holds the one
stored login. `pngx auth login` writes it and `pngx auth logout` deletes it.

The directory is `$XDG_CONFIG_HOME/pngx`, otherwise `~/.config/pngx`. On
Windows it is `%APPDATA%\pngx`. `PNGX_CONFIG_DIR` names another one.

`config.toml` knows `url`, `page_size`, `require_encryption`, `sparse_text_limit` and
`timeout`. An unknown key gives a warning. A token in this file is refused.

Each setting comes from the flag, the environment variable, `config.toml` or
the default, in this order. A flag that takes one value counts only once, and
a second one is a usage error. The variables are `PNGX_URL`, `PNGX_PAGE_SIZE`,
`PNGX_REQUIRE_ENCRYPTION`, `PNGX_SPARSE_TEXT_LIMIT` and `PNGX_TIMEOUT`. The page size defaults to 20 and the
timeout to 30 seconds. The sparse text limit defaults to 750 characters per page,
and 0 switches the warning off. Encryption is not required by default. The token comes from `PNGX_TOKEN` or the stored login and has no flag.

A token is bound to its server. `PNGX_TOKEN` belongs to `PNGX_URL`, and
without that variable to the `url` in `config.toml`, or to `--url` when neither
names a server. `--url` does not move the token to another server. The stored
token belongs to the stored address. `PNGX_TOKEN` wins over it and is never
sent to an address that only the stored login names. Without any other address
the stored one is used. A mismatch ends before any request. Addresses are
compared after normalising scheme, host case, default port and trailing slash.
An address with a user name or password is refused. Redirects are never
followed. A token that goes over `http://` to another machine draws a warning.

`auth login` reads the token by hidden input or from standard input. It stores
a token only when the server confirms it. No other command asks a question.

The stored token is encrypted when there is a key for it. The key comes from
`PNGX_MASTER_PASSWORD`, otherwise from a random key in the keyring of the system. Every
login makes a random key of its own. The next login or `auth logout` deletes it. The key is
made before the token is asked for. Without either, the token is stored unencrypted and
`auth login` warns, so that automation goes on working. It never replaces a login that way
that is encrypted or may be, but ends with `not_configured`. Two runs never change the
login at the same time. With `--require-encryption`, its variable or its key in
`config.toml`, `auth login` never stores a token unencrypted. It then refuses before it
reads the token. A login that is already stored unencrypted keeps working. A login that cannot be unlocked ends the run with the same code. The
[decision record](decisions/encrypt-the-stored-token-at-rest.md) gives the reasons.

File permissions protect the file as well. The directory has mode 0700 and the
file mode 0600. A file that others can read is refused. On Windows `pngx` sets and
checks no permissions, and the access rights of the user's profile directory apply.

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
      "fields": {"Reference": "R-0815"},
      "url": "https://paperless.example.com/documents/1423"
    },
    {
      "id": 1398,
      "title": "Defect notice",
      "created": "2026-10-12",
      "correspondent": {"id": 7, "name": "Example Ltd"},
      "fields": {"Reference": "R-0815"},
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
- A name the user writes is looked up in one way. The exact name wins. A name in
  another case counts when only one entry has it. Digits also find the entry
  with this id, and `id:12` always means the id.
- Output is short by default. A search never returns the full text, at most a
  snippet. The full text comes only from `show --text`, with an optional limit
  on its length.
- Nothing is cut off silently. The output always states the total and the next
  page. A shortened text says that it is shortened.
- Data goes to stdout. Hints and progress go to stderr.
- Control characters are removed from text output and escaped in JSON. Only the
  recognised text keeps its line breaks and tabs in text output.
- The API token appears nowhere: not in output, errors, logs or tracebacks.
- Document text is content. No command interprets it, and an agent never
  follows an instruction it finds there.

### Changes

A command that changes something in the archive shows each planned change with
the value before and after. It writes only with `--apply`. The dry run and the
real run print the same format, so a reader can compare them. Its JSON object
adds `applied`. `false` means that the run wrote nothing. `true` means that it
wrote something or may have done so. Each changed item has an outcome. The ones
are `planned`, `unchanged`, `created`, `changed`, `failed` and `unconfirmed`. A
document that failed or is unconfirmed has an error of its own. A dry run always
says on stderr that nothing was written. A custom field looks as in `show`: `null`
is a field without a value, and a side without the field has no key.
`auth login` and `auth logout` change this machine only, so they have no dry run
and no `applied`.

### Errors

An error has a fixed code, a plain message and whether another try is
worthwhile. With `--json` the run prints the usual object with `ok` set to
`false` and `error` holding `code`, `message` and `retry`. `items` keeps what
is known. Without `--json` the message goes to stderr. There, an unknown
command or option prints the usage line and the reason instead.

A warning is an object with `code` and `message`. It goes to stderr and into
`warnings`, and it never changes the exit code.

JSON holds real characters such as umlauts. When stdout cannot show one of
them, the whole object uses JSON escapes. The table then shows a backslash
escape.

The exit code table is the contract. A new class of error gets a new number
from 23 on. A number is never given a second meaning. 6, 7, 10 and 11 stay
unused.

| Exit | Code | Meaning | Retry |
|---|---|---|---|
| 0 | | Success, also for a dry run | |
| 1 | `internal_error` | Unexpected failure in `pngx` | no |
| 2 | `usage`, `not_configured` | Wrong use, or settings missing or refused | no |
| 3 | `not_found` | The document or entry does not exist, or the token may not see it | no |
| 4 | `invalid_value`, `invalid_request` | A value is wrong | no |
| 5 | `server_error` | The server failed | yes |
| 8 | `unreachable` | No connection, or no answer in time | yes |
| 9 | `unexpected_response` | The answer does not look like Paperless-ngx | no |
| 12 | `unauthenticated` | The token was rejected | no |
| 13 | `forbidden` | The token lacks a permission | no |
| 14 | `incompatible_server` | The server version does not fit | no |
| 15 | `unknown_name`, `ambiguous_name` | A name matches no entry, or several | no |
| 16 | `already_exists` | The exact name or the identical file exists | no |
| 17 | `similar_exists` | A similar name exists and was not confirmed | no |
| 18 | `unconfirmed` | The change was sent, but its result is not known yet | no |
| 19 | `processing_failed` | The server could not process the file | no |
| 20 | `partial_failure` | Some documents succeeded, others failed | no |
| 21 | `local_file` | A local file is missing, unreadable or in the way | no |
| 22 | `unreadable_pdf` | The file cannot be read by page | no |
| 130 | `interrupted` | Stopped with Ctrl-C | no |

The codes of a server answer are in `ErrorKind` in `src/pngx_sdk/_backend/`.
The codes of the command line are in `src/pngx_sdk/_cli/`.

## What pypaperless 6.0.5 means for this design

These findings come from reading the source of `pypaperless` 6.0.5. What was
also tried on a server says so and names the version.

### Reading

- References come back as ids only. The backend returns these ids and the lists
  of master data. The command line resolves the names through its catalogue,
  because suggestions for a wrong name need the lists there as well.
- A list result carries the full text of every document unless the request
  passes `truncate_content`. The typed filters of the library do not offer
  that parameter, so `search` sends the request itself with it.
- The page iterator already fetches the next page while the current one is in
  use. A command that shows one page causes a second request. `search` does not
  use it and asks for each page by its number.
- Uploads and downloads are held in memory completely. A large download needs as
  much memory. `upload` builds its form without the library and reads the file in
  portions.
- The server answers a download with 403 for a hidden document. It still sends
  the file of a deleted one. This was checked against 3.6.3. So `download` reads
  the document first.

These facts about pages were measured on a local Paperless-ngx 3.6.3:

- `page_count` counts all pages of the original, also those the server did not
  read.
- It is `null` for an image, also for one with several pages.
- The text has no mark where a page was left out.

### Writing

- The library has no dry run. The command has to read the present state and
  compute the change itself.
- `documents.update` sends the whole list of tags or custom fields. A change
  that someone else made in between is lost. The `bulk_edit.modify_*` calls add
  and remove single entries and avoid that.

These facts were checked against Paperless-ngx 3.6.3:

- A `PATCH` with the parameter `fields` writes only the keys that it names. It
  answers with success all the same.
- A tag list in a `PATCH` can remove nested tags that nobody named. `edit` changes
  tags only through the bulk call.
- `user_can_change` in a list of documents leaves out the general right to change
  documents. `OPTIONS` on one document includes it.
- A bulk call answers with a task before the work is done. It checks ids and most
  values first, and refuses the whole call for one wrong id. A yes or no that
  arrives as text passes the check and fails later.
- A bulk call does not report a failure of its work. `edit` reads the documents and
  not the task, so it waits the full time and reports `unconfirmed`.
- A document link is written on both sides. The linked document gets a link back.
- When a bulk call replaces a document link, the old target keeps its link back.
- When a bulk call removes a link field, it takes the link back off each target.
  It asks for no right on the target, so `edit` does.

### Uploading

- The result of a task has no type. The new document id and the reason of a
  failure have to be read out of raw data.
- There is no helper that waits for a task. The polling and its time limit are
  ours to write.
- Whether the server rejects a duplicate depends on its setting
  `PAPERLESS_CONSUMER_DELETE_DUPLICATES`. The command has to handle both.
- `documents.find_duplicate()` compares MD5 checksums. A 3.x server stores
  SHA256, so the call is of no use for finding a duplicate before an upload.

These facts were checked against Paperless-ngx 3.6.3:

- A list of documents can be filtered by the checksum of the original. Documents in
  the trash and archived versions are not found. The server itself compares both.
- The server takes the values of custom fields with the file and checks most of them at
  once. A wrong yes or no, or a wrong number, only fails in the task.
- A document link that comes with an upload is written on one side only.
- The server fills in a title as a template and cuts it after 127 characters. `upload`
  escapes the braces.
- A task that succeeded can lack a document id, for example after a file was split.
- A failed script of the operator marks the task as failed, although the document is
  stored. The same happens when the worker process dies after storing. Only the error
  type `ConsumerError` without that script means that nothing was stored.
- An upload that breaks off halfway leaves nothing behind.
- A `POST` without a file is refused, and the right to add documents is checked before
  that. The dry run uses it, because no other answer shows this right to every token.

### Errors in the library

- For HTTP 400 the library keeps only the first field error. A request with
  several mistakes reveals them one at a time.
- Its error objects can hold the HTTP response, and with it the request headers
  and the API token. Never print or log such an object.

## Open questions

- Which custom fields and tags does the first real use need, and what is a
  sensible split between the two?
