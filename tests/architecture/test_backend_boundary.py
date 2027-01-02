"""Architecture invariant: the client library stays replaceable.

``pypaperless`` and the libraries it brings along are imported by one
subpackage, that subpackage is imported by the factory alone, and the contract
between them and the CLI imports neither. Replacing the library then means
adding a sibling subpackage and changing one line of the factory.
"""

import ast
import pathlib

import pytest

from tests.architecture._ast_support import called_name, parse_module
from tests.architecture._tracked_files import tracked_python_files

_ROOT = pathlib.Path(__file__).parents[2]
_LIBRARIES = {"pypaperless", "httpx", "pydantic", "pydantic_settings"}
_ADAPTER = "pngx_sdk._backends._pypaperless"
_FACTORY = "pngx_sdk._backends._factory"
_CONTRACT = "pngx_sdk._backend"
_PDF_LIBRARY = "pypdf"
_PDF_READER = "pngx_sdk._pdf"
_ENCRYPTION_LIBRARIES = {"cryptography", "keyring"}
_ENCRYPTION = "pngx_sdk._encryption"
_ENCRYPTION_FAKES = {"tests._keyring_backends", "tests._failing_argon2"}
_IMPORT_CALLS = {"import_module", "__import__"}


def _names_imported_by(node: ast.AST) -> set[str]:
    if isinstance(node, ast.Import):
        return {alias.name for alias in node.names}
    if isinstance(node, ast.ImportFrom):
        assert node.level == 0, "relative imports hide what they reach"
        return {f"{node.module}.{alias.name}" for alias in node.names}
    if isinstance(node, ast.Call) and called_name(node) in _IMPORT_CALLS:
        return {ast.unparse(node.args[0]).strip("'\"")}
    return set()


def _imports_in(tree: ast.AST) -> set[str]:
    """Every dotted name an import statement or an import call reaches."""
    return set[str]().union(*map(_names_imported_by, ast.walk(tree)))


def _module_name(path: str) -> str:
    dotted = path.removeprefix("src/").removesuffix(".py").replace("/", ".")
    return dotted.removesuffix(".__init__")


def _within(name: str, package: str) -> bool:
    return name == package or name.startswith(f"{package}.")


def _imports_by_module(*roots: str) -> dict[str, set[str]]:
    return {
        _module_name(path): _imports_in(parse_module(_ROOT / path))
        for path in tracked_python_files(*roots)
    }


def _importers_of(package: str, imports: dict[str, set[str]]) -> set[str]:
    return {
        module
        for module, names in imports.items()
        if any(_within(name, package) for name in names)
    }


def test_only_the_adapter_imports_the_library() -> None:
    imports = _imports_by_module("src", "tests")

    importers = set[str]().union(
        *(_importers_of(library, imports) for library in _LIBRARIES)
    )

    assert importers, "the sweep no longer finds the adapter"
    assert {name for name in importers if not _within(name, _ADAPTER)} == set()


def test_only_the_factory_imports_the_adapter() -> None:
    importers = _importers_of(_ADAPTER, _imports_by_module("src", "tests"))

    assert {name for name in importers if not _within(name, _ADAPTER)} == {_FACTORY}


def test_the_contract_depends_on_nothing_else_of_the_package() -> None:
    imports = _imports_by_module("src/pngx_sdk/_backend")

    reached = {
        name
        for names in imports.values()
        for name in names
        if _within(name, "pngx_sdk") and not _within(name, _CONTRACT)
    }

    assert imports
    assert reached == set()


def test_only_the_pdf_package_imports_the_pdf_library() -> None:
    importers = _importers_of(_PDF_LIBRARY, _imports_by_module("src", "tests"))

    assert importers, "the sweep no longer finds the PDF package"
    assert {name for name in importers if not _within(name, _PDF_READER)} == set()


def test_the_pdf_package_depends_on_nothing_else_of_the_package() -> None:
    imports = _imports_by_module("src/pngx_sdk/_pdf")

    reached = {
        name
        for names in imports.values()
        for name in names
        if _within(name, "pngx_sdk") and not _within(name, _PDF_READER)
    }

    assert imports
    assert reached == set()


@pytest.mark.parametrize("library", sorted(_ENCRYPTION_LIBRARIES))
def test_only_the_encryption_package_imports_its_libraries(library: str) -> None:
    importers = _importers_of(library, _imports_by_module("src", "tests"))

    outside = {name for name in importers if not _within(name, _ENCRYPTION)}
    assert importers - outside, "the sweep no longer finds the encryption package"
    assert outside <= _ENCRYPTION_FAKES


def test_the_encryption_package_depends_on_nothing_else_of_the_package() -> None:
    imports = _imports_by_module("src/pngx_sdk/_encryption")

    reached = {
        name
        for names in imports.values()
        for name in names
        if _within(name, "pngx_sdk") and not _within(name, _ENCRYPTION)
    }

    assert imports
    assert reached == set()


def test_the_cli_reaches_backends_through_the_factory() -> None:
    reached = {
        name
        for names in _imports_by_module("src/pngx_sdk/_cli").values()
        for name in names
        if _within(name, "pngx_sdk._backends") and not _within(name, _FACTORY)
    }

    assert reached == set()


@pytest.mark.parametrize(
    "source",
    [
        "import pypaperless",
        "import pypaperless.exceptions as errors",
        "from pypaperless import PaperlessClient",
        "def late():\n    from pypaperless.models import Document",
        "import importlib\nimportlib.import_module('pypaperless')",
    ],
)
def test_every_spelling_of_an_import_is_seen(source: str) -> None:
    names = _imports_in(ast.parse(source))

    assert any(_within(name, "pypaperless") for name in names)
