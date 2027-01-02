# Encrypt the stored token at rest

**Status:** accepted

---

## Context

`auth login` keeps the API token in `credentials.json`. The access rights of that
file protect it from other users of the machine. They mean nothing once the bytes
leave it, in a backup, a snapshot or on a stolen disk.

The
[nextlabs SDK](https://github.com/stevenengland/nextlabs_rest_api/blob/main/docs/adr/0003-encrypt-cli-token-cache-at-rest.md)
of the same author has solved this for its own command line. Its design covers more
than `pngx` needs. It caches several tokens of several accounts, and it may ask for a
passphrase. `pngx` stores one short token, and only `auth login` may ask a question.

A program that runs under the account of the user is out of scope. It can read
the keyring and the memory of `pngx` as well.

## Decision

`auth login` encrypts the token when it has a key. It never fails for the lack of one.

1. The cipher is AES-256-GCM with a new nonce for every login. Every other entry of
   the file is authenticated with the token. Nobody can change the server address in
   the file and have the token sent there.
2. The key comes from `PNGX_MASTER_PASSWORD` through Argon2id, otherwise from a
   random key of 32 bytes in the keyring of the system. The file names the source.
   Setting the variable later does not lock out a login with a key in the keyring.
3. The costs of Argon2id belong to the code: three passes, four lanes and 64 MiB, the
   second recommendation of RFC 9106. A changed file cannot ask for more. When a machine
   has too little memory or no Argon2id, nothing is stored.
4. Without a key the token is stored in the clear, with the warning
   `unencrypted_login`. Scripts on machines without a keyring go on working.
5. A file that cannot be unlocked ends the run with `not_configured`. It is never
   read as an unencrypted one. A wrong key, a change and damage give the same message.
6. Reading never creates a key and never rewrites a file. An unencrypted file is
   encrypted by the next login. Only a regular file of up to 64 KiB is read.
7. A keyring that is missing, locked, broken or silent for 30 seconds counts as no
   source.
8. `pngx` uses the keyrings of the systems only: the macOS Keychain, the Windows
   Credential Manager, the Secret Service and KWallet. Other plugins of the library can
   store in the clear. Some ask for a password on the terminal. When `pngx` stops
   waiting for such a one, the terminal stays without echo.
9. `auth logout` leaves the key in the keyring.

The file stays JSON. Version 2 looks like this:

```json
{
  "version": 2,
  "url": "https://paperless.example.com",
  "key_source": "password",
  "salt": "…",
  "nonce": "…",
  "ciphertext": "…"
}
```

`key_source` is `password` or `keyring`. Only a password has a `salt`. The binary
values are Base64. The authenticated bytes are the JSON of all entries but
`ciphertext`, with sorted keys. Another cost or cipher needs another version.

### Taken from the nextlabs design

AES-256-GCM with an authenticated header, the order of the key sources, Argon2id with
costs owned by the code, the random key in the keyring, the plain fallback with a
warning, one message for every failed decryption, and the migration at the next write.

### Dropped from it

- **The prompt for a passphrase, the remembered choice and its hints.** No command but
  `auth login` asks a question.
- **The second key that wraps the first, and the binary format.** They make a change of
  the password cheap for a large file. Here a new login does the same.
- **The test entry in the keyring.** `pngx` reads a new key back, which shows the same
  without another entry.
- **`argon2-cffi`.** `cryptography` offers Argon2id, and `pypdf` needs that library
  anyway.

## Alternatives

- **Refuse to store a token without a key.** This is the stricter choice. It would break
  every script on a server without a keyring.
- **Put the token itself into the keyring.** This needs no cipher. Machines without a
  keyring would need a second way of storing, and the file would still have to hold
  the address.
- **Delete the key at logout.** Old copies of the file in a backup would then be
  worthless. Settings directories share the key, so the logins in the others would be
  lost too. A logout would also have to wait for a locked keyring. The token is only
  worthless once it is removed in Paperless-ngx, and `auth logout` says so.

## Consequences

- A backup that holds the file and also the key protects nothing. This concerns a
  master password in a script next to the file, and a keyring that opens without a
  password.
- A login with a master password is as strong as that password.
- A run that uses the login waits up to 30 seconds for a locked keyring.
- Whoever can write the file can replace it with a login of their own. The encryption
  does not prevent that, and the access rights of the directory do.
- `keyring` and `cryptography` are direct dependencies. The lower bound of
  `cryptography` is 48.0.1, because later versions have no wheels for Intel Macs and
  32-bit Windows.
