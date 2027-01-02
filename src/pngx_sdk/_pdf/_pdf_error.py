"""The one error of the package."""


class PdfError(Exception):
    """A PDF that cannot be read.

    The message is a plain sentence that says why. It never quotes the library,
    so it is safe to print.
    """
