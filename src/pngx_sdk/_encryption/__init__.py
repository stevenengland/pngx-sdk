"""Encryption of one short secret, and the key for it.

This package is the only code that imports ``cryptography`` and ``keyring``. It
imports nothing else of ``pngx_sdk``, so the CLI hands it a secret and gets
back entries for a file, or the other way round.
"""
