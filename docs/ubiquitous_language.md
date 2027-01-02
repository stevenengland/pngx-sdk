# Ubiquitous language

The words this project uses, in code, documentation and commands.

When this project and Paperless-ngx disagree on a name, Paperless-ngx wins.
The German column holds the words German-speaking users are likely to say. The
labels in the German web interface may differ.

## Paperless-ngx terms

| Term | German | Definition |
|---|---|---|
| **Document** | Dokument | One archived file with its recognised text and its metadata. |
| **Recognised text** | Erkannter Text | What the text recognition (OCR) read from the file. The REST API calls it `content`. |
| **Page count** | Seitenzahl | How many pages the file of a document has. The REST API calls it `page_count`. An image has none. |
| **Archived version** | Archivversion | The searchable PDF the server makes from a file. |
| **Original** | Original | The file as it was uploaded. |
| **Metadata** | Metadaten | Everything that describes a document: title, dates, tags, correspondent, type and custom fields. |
| **Tag** | Tag, Schlagwort | A label. A document can have many. |
| **Nested tag** | Untergeordnetes Schlagwort | A tag below another one. A document that has it also has the ones above. |
| **Correspondent** | Korrespondent | The person or organisation a document comes from or goes to. A document has at most one. |
| **Document type** | Dokumenttyp | The kind of document, such as invoice or contract. A document has at most one. |
| **Custom field** | Eigenes Feld, benutzerdefiniertes Feld | A typed field the user defines, such as a due date or a reference number. |
| **Storage path** | Speicherpfad | A rule that decides where the server files a document on disk. |
| **Created date** | Ausstellungsdatum | The date of the document itself, such as the date of a letter. |
| **Added date** | Hinzugefügt am | The time the document entered the archive. |
| **Note** | Notiz | A comment on a document. |
| **Consumption** | Verarbeitung | What the server does with a new file: recognise, classify, archive. |
| **Task** | Aufgabe | The server's record of a background job, such as one consumption. |
| **Duplicate** | Dublette | A file whose content is already in the archive. |
| **Matching** | Zuordnung | The rule by which the server assigns an entry to new documents. |
| **API token** | API-Token | The secret that identifies a user to the REST API. |

## Project terms

| Term | Definition |
|---|---|
| **Master data** | Tags, correspondents, document types and custom fields together. German: Stammdaten. |
| **Backend** | What talks to the server on behalf of the command line. A protocol in `_backend`. |
| **Adapter** | An implementation of the backend on top of one library, in `_backends`. |
| **Port** | A group of backend operations, such as `documents` or `master_data`. |
| **Catalogue** | The master data of one run. It leads from an id to a name and from a name to its entry. |
| **Candidate** | An entry that a refused name could have meant. |
| **Filter** | A condition that narrows a search, such as a tag. A document must meet all of them. |
| **Condition** | A filter on the value of a custom field: a name, a sign and a value. |
| **Query** | A search in the syntax of Paperless-ngx, given with `--query`. The plain text of a search is no query. |
| **Snippet** | The text around a match of a search. |
| **Sparse text** | Little recognised text for the number of pages. A sign that text may be missing. |
| **Text by page** | The text of each page, read from the PDF. It can differ from the recognised text. |
| **Page number** | The position of a page in the PDF, starting at 1. The paper can show another number. |
| **Connection** | The address of a server, the API token for it and the time limit of a request. |
| **Setting** | A value that steers a run, such as the address, the page size or the timeout. |
| **Source** | The place a setting comes from: a flag, the environment, `config.toml` or the stored login. |
| **Login** | A server address together with the API token that belongs to it. |
| **Stored login** | The one login that `auth login` keeps in `credentials.json`. |
| **Master password** | The password in `PNGX_MASTER_PASSWORD`. It encrypts the stored login. |
| **Keyring** | The store for secrets that the operating system offers, such as the macOS Keychain. It can hold the key of the stored login. |
| **Key source** | Where the key of the stored login comes from: the master password or the keyring. |
| **Error kind** | The stable code that says why a backend operation failed. |
| **Slice** | One command with everything it needs, from the backend operation to the output. |
| **Dry run** | A run that shows the planned change and writes nothing. |
| **Outcome** | What became of a change. |
| **Step** | The part of a change that the server takes in one kind of request. |
| **State** | The changeable metadata of a document at one moment. |
| **Unconfirmed** | A change that was sent without a clear answer. |
| **Copy** | Another document that holds the same file. |
| **Similar name** | A name that may mean an existing entry. |
