# Encrypt the stored token at rest

**Status:** accepted

**Supersedes:**
[decision D5 of #11](https://github.com/stevenengland/pngx-sdk/issues/11#issuecomment-8281503284),
"Protect the login file by permissions, not encryption". It is also recorded in
[#13](https://github.com/stevenengland/pngx-sdk/issues/13#issuecomment-8243356028).

---

## Context

`auth login` keeps the API token in `credentials.json`. The access rights of that
file protect it from other users of the machine. They mean nothing once the bytes
leave it, in a backup, a snapshot or on a stolen disk.

Decision D5 chose the access rights alone, because a keyring was a new dependency. The
access rights stay. They no longer stand alone.

The
[nextlabs SDK](https://github.com/stevenengland/nextlabs_rest_api/blob/main/docs/adr/0003-encrypt-cli-token-cache-at-rest.md)
of the same author has solved this for its own command line. Its design covers more
than `pngx` needs. It caches several tokens of several accounts, and it may ask for a
passphrase. `pngx` stores one short token, and only `auth login` may ask a question.

A program that runs under the account of the user is out of scope. It can read
the keyring and the memory of `pngx` as well.

## Decision

`auth login` encrypts the token when it has a key. It fails for the lack of one when it
would replace a login that is encrypted or may be, and when the user requires encryption.

1. The cipher is AES-256-GCM with a new nonce for every login. Every other entry of
   the file is authenticated with the token. Nobody can change the server address in
   the file and have the token sent there.
2. The key comes from `PNGX_MASTER_PASSWORD` through Argon2id, otherwise from a
   random key of 32 bytes in the keyring of the system. The file names the source.
   Setting the variable later does not lock out a login with a key in the keyring. A
   new login takes the first source that has a key, and says which one it was.
3. The costs of Argon2id belong to the code: three passes, four lanes and 64 MiB, the
   second recommendation of RFC 9106. A changed file cannot ask for more. When a machine
   has too little memory or no Argon2id, nothing is stored.
4. Without a key the token is stored in the clear, with the warning
   `unencrypted_login`. Scripts on machines without a keyring go on working. One policy
   says what such a login may replace: nothing, or another login in the clear. An
   encrypted login, a damaged file and a file that cannot be read stay. `auth login` then
   refuses and names the ways out: unlock the keyring, set the variable, or run
   `auth logout` first. A keyring that is locked for a moment therefore never weakens a
   login.
5. A file that cannot be unlocked ends the run with `not_configured`. It is never
   read as an unencrypted one. A wrong key, a change and damage give the same message.
   `auth status` calls a file encrypted only when it has every part of an encrypted
   login. It calls it unencrypted only when the token stands there in the clear.
   Otherwise it shows `null`.
6. Reading never creates a key and never rewrites a file. An unencrypted file is
   encrypted by the next login. Only a regular file of up to 64 KiB is read. It is opened
   once, and what is checked is the opened file. A run unlocks it once. When that fails, it
   looks at the file a second time. It tries again only when another login has replaced the
   file, because that one has deleted the key.
7. A keyring that is missing, locked, broken or silent for 30 seconds counts as no
   source.
8. `pngx` uses the keyrings of the systems only: the macOS Keychain, the Windows
   Credential Manager, the Secret Service and KWallet. Other plugins of the library can
   store in the clear. Some ask for a password on the terminal. When `pngx` stops
   waiting for such a one, the terminal stays without echo.
9. Every login makes a key of its own in the keyring, under a random id of 16 bytes. The
   file holds the id as `key_id`. No key is ever overwritten, so two logins at once
   cannot lose the key of each other. Each key has a service of its own, because the
   Windows keyring moves the entries of one service around.
10. Once the new file is in place, `auth login` deletes the key of the login it has
    replaced. `auth logout` deletes the key after the file. Neither fails when the keyring
    does. An id from the file is used only when it is 32 hexadecimal digits. A changed
    file therefore never reaches an entry of another program. The id does not show whose
    key it is, so the key goes only when it opens the login that is removed. When
    `credentials.json` is a link, both commands change the link alone. The file behind it
    stays as it is, also with a token in the clear, and keeps its key. It can be the login
    of another settings directory.
11. `auth login` makes the key before it asks for the token, and reads it back from the
    keyring. A keyring can answer a question and still keep nothing. A login that ends
    without a stored token takes the new key back.
12. Only one run at a time changes the login. It locks `credentials.lock` next to the
    file, looks at the stored login again, applies the policy and replaces or deletes the
    file. The system ends the lock with the process, so the lock file stays and means
    nothing by itself. Nobody holds the lock while a person types or while the server or
    the keyring is asked. Reading needs no lock.
13. A run waits ten seconds for the lock. Then it ends with `local_file`. So does a run in
    a directory that allows no lock. Nothing changes in either case, because nobody can
    exclude a second run then.
14. The setting `require_encryption` is off by default. With it, `auth login` never stores
    a token in the clear. It refuses before it asks for the token, so automation fails
    before anything is written. The policy of point 4 then has a second reason to ask for
    a key, and the message names the setting. It concerns only the writing of a login. A
    login that is stored in the clear keeps working, and nothing rewrites it.

The setting is the choice of the owner of the project. It is a guard against mistakes.
Whoever can edit `config.toml` can switch it off, so it stops no attacker.

The file stays JSON. Version 2 looks like this with a password:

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

With a key in the keyring, `key_source` is `keyring`, and `key_id` takes the place of
`salt`. The binary values are Base64, and the id is hexadecimal. The authenticated bytes
are the JSON of all entries but `ciphertext`, with sorted keys. Another cost or cipher
needs another version.

### Taken from the nextlabs design

AES-256-GCM with an authenticated header, the order of the key sources, Argon2id with
costs owned by the code, the random key in the keyring, the plain fallback with a
warning, the refusal to write without a key over an encrypted file, one message for every
failed decryption, and the migration at the next write.

### Dropped from it

- **The prompt for a passphrase, the remembered choice and its hints.** No command but
  `auth login` asks a question.
- **The second key that wraps the first, and the binary format.** They make a change of
  the password cheap for a large file. Here a new login does the same.
- **The test entry in the keyring.** `pngx` makes the real key and reads it back, which
  shows the same without another entry.
- **`argon2-cffi`.** `cryptography` offers Argon2id, and `pypdf` needs that library
  anyway.

## Alternatives

- **Require encryption from everybody.** This is the stricter choice. It would break
  every script on a server without a keyring.
- **Put the token itself into the keyring.** This needs no cipher. Machines without a
  keyring would need a second way of storing, and the file would still have to hold
  the address.
- **One key in the keyring for all logins.** This leaves fewer entries behind. Two first
  logins at once can overwrite the key of each other, and the keyring offers no lock
  against that. A logout could never delete the key, because another settings directory
  may use it.
- **Replace a damaged file without a key.** It may have been encrypted, and nobody could
  tell afterwards. `auth logout` removes such a file on request.
- **Go on without a lock where there is none.** Two logins at once could then end in the
  clear without a word. Nearly every file system has locks.

## Consequences

- A backup that holds the file and also the key protects nothing. This concerns a
  master password in a script next to the file, and a keyring that opens without a
  password.
- A login with a master password is as strong as that password.
- A run that uses the login waits up to 30 seconds for a locked keyring. So does a
  logout, after it has deleted the file.
- A key can stay behind in the keyring, when it was locked, when `pngx` was stopped at a
  bad moment, or when the key does not open the removed login. It opens nothing without
  its file.
- A new login or a logout does not invalidate the token. Old copies of the file may still
  open. The copy of a login with a key in the keyring opens nothing once that
  key is deleted. It still opens when the deletion failed, or when a copy of the keyring
  has the key. The copy of a login with a master password still opens with that password,
  because it holds its own salt. The copy of an unencrypted file shows the token. Only
  removing the token in Paperless-ngx makes every copy useless.
- A copied settings directory loses its login when the original one deletes the key.
- A `pngx` that is killed while it writes can leave a temporary file with the new login
  next to `credentials.json`.
- Whoever can write the file can replace it with a login of their own. The encryption
  does not prevent that, and the access rights of the directory do.
- `keyring` and `cryptography` are direct dependencies. The lower bound of
  `cryptography` is 48.0.1, because later versions have no wheels for Intel Macs and
  32-bit Windows.
