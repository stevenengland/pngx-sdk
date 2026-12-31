"""Report, as JSON on stdout, what a clean artifact environment installed.

Executed by the artifact tier as ``python -I _probe.py`` inside a throwaway
virtual environment; it must import nothing from the repository.
"""

import importlib
import json
import pkgutil
import sys
from importlib import metadata, resources

DISTRIBUTION = "pngx-sdk"
PACKAGE = "pngx_sdk"
RUNS_ON_IMPORT = f"{PACKAGE}.__main__"


def _shipped_modules(package_path: list[str]) -> list[str]:
    walked = pkgutil.walk_packages(package_path, prefix=f"{PACKAGE}.")
    names = [PACKAGE, *(module.name for module in walked)]
    return sorted(name for name in names if name != RUNS_ON_IMPORT)


def _report() -> dict[str, object]:
    package = importlib.import_module(PACKAGE)
    modules = _shipped_modules(list(package.__path__))
    for name in modules:
        importlib.import_module(name)
    distribution = metadata.metadata(DISTRIBUTION)
    return {
        "version": metadata.version(DISTRIBUTION),
        "package_file": package.__file__,
        "imported": modules,
        "py_typed": resources.files(PACKAGE).joinpath("py.typed").is_file(),
        "license_expression": distribution.get_all("License-Expression") or [],
        "license_files": distribution.get_all("License-File") or [],
        "classifiers": distribution.get_all("Classifier") or [],
        "requires_dist": distribution.get_all("Requires-Dist") or [],
        "requires_python": distribution.get_all("Requires-Python") or [],
        "installed": {
            installed.name: installed.version for installed in metadata.distributions()
        },
    }


if __name__ == "__main__":
    sys.stdout.write(json.dumps(_report()))
