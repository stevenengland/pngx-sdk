"""The text of a PDF file, page by page.

This package is the only code that imports ``pypdf``. It imports nothing else
of ``pngx_sdk``, so the CLI hands it the bytes of a file and gets back pages
or a ``PdfError``.
"""
