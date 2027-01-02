"""The one error of the package."""


class SecretBoxError(Exception):
    """A secret that cannot be encrypted or decrypted.

    The message is a plain sentence that says why. It quotes neither the secret,
    nor a key, nor a library, so it is safe to print.
    """
