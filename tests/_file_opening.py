"""Watches a file from below, whichever way the code under test opens it."""

import functools
import os
import pathlib
import sys
from collections.abc import Callable, Generator
from contextlib import contextmanager

from mockito import when


class WatchedFile:
    """Counts the openings of one file.

    Attributes:
        path: The file.
        before: Runs right before the first opening, after every check that
            came earlier.
        openings: How often the file was opened.
    """

    def __init__(self, path: str, before: Callable[[], None] | None) -> None:
        self.path = path
        self.before = before
        self.openings = 0

    def notice(self, opened: object) -> None:
        """Take the path of any file that is about to be opened."""
        if str(opened) != self.path:
            return
        self.openings += 1
        before = self.before
        self.before = None
        if before:
            before()


_watched: list[WatchedFile] = []


def _on_event(event: str, arguments: tuple[object, ...]) -> None:
    if event == "open" and _watched:
        _watched[-1].notice(arguments[0])


@functools.cache
def _install_hook() -> None:
    """Python cannot remove such a hook, so the process gets only one."""
    sys.addaudithook(_on_event)


@contextmanager
def watched(
    path: pathlib.Path, before: Callable[[], None] | None = None
) -> Generator[WatchedFile, None, None]:
    """Watch a file for the time of the block."""
    _install_hook()
    _watched.append(WatchedFile(os.fspath(path), before))
    try:
        yield _watched[-1]
    finally:
        _watched.pop()


def forbid_reading(path: pathlib.Path) -> None:
    """Take the right to read a file away, also from root, whom no mode stops."""
    path.chmod(0o200)
    really_open = os.open
    when(os).open(...).thenAnswer(really_open)
    when(os).open(os.fspath(path), ...).thenRaise(PermissionError("sesame"))
