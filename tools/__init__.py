"""Developer tooling: check, test, build and lock helpers.

Marks ``tools`` as a regular package so ``from tools import lock`` resolves in
the tests. Running a module here as a script (``python tools/checks.py``) is
unaffected.
"""
