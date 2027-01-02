# Changelog

## 0.1.0 - 2027-01-02

The first release of `pngx`, a command line client for Paperless-ngx 3.0 or newer. It needs Python 3.12 or newer.

```bash
pip install pngx-sdk
```

### Features

- Search, read, upload, edit and tag documents, with readable tables and a fixed JSON format ([#21](https://github.com/stevenengland/pngx-sdk/pull/21))
- Save the files of several documents in one call ([#28](https://github.com/stevenengland/pngx-sdk/pull/28))
- Show the number of pages and warn about sparse text ([#29](https://github.com/stevenengland/pngx-sdk/pull/29))
- Print the text of a document page by page from the PDF ([#30](https://github.com/stevenengland/pngx-sdk/pull/30), [#31](https://github.com/stevenengland/pngx-sdk/pull/31))
- Encrypt the stored token at rest, and refuse a login without encryption on request ([#32](https://github.com/stevenengland/pngx-sdk/pull/32))

### Good to know

- This version is pre-alpha. The commands work, but they may still change.
- `pngx` changes something on the server only with `--apply`. Without it, a command shows what it would do.
- Without a keyring and without `PNGX_MASTER_PASSWORD`, `pngx auth login` stores the token unencrypted and warns you.

**All changes**: https://github.com/stevenengland/pngx-sdk/commits/0.1.0
