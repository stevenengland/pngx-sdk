"""An sdist small enough to build in a test, with no build requirement to fetch."""

import io
import tarfile
from pathlib import Path

_ROOT = "pngx_sdk-0.0.0"
_PYPROJECT = """\
[build-system]
requires = []
build-backend = "tiny_backend"
backend-path = ["."]
"""
_BACKEND = """\
import pathlib
import zipfile


def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):
    name = "pngx_sdk-0.0.0-py3-none-any.whl"
    with zipfile.ZipFile(pathlib.Path(wheel_directory, name), "w") as wheel:
        for module in pathlib.Path("pngx_sdk").iterdir():
            wheel.writestr(f"pngx_sdk/{module.name}", module.read_bytes())
        for source, target in (("PKG-INFO", "METADATA"), ("WHEEL", "WHEEL")):
            content = pathlib.Path(source).read_bytes()
            wheel.writestr(f"pngx_sdk-0.0.0.dist-info/{target}", content)
        wheel.writestr("pngx_sdk-0.0.0.dist-info/RECORD", "")
    return name
"""
_PKG_INFO = """\
Metadata-Version: 2.1
Name: pngx-sdk
Version: 0.0.0
"""
_WHEEL = """\
Wheel-Version: 1.0
Root-Is-Purelib: true
Tag: py3-none-any
"""


def write_tiny_sdist(directory: Path, *modules: str) -> Path:
    """Write an sdist of ``pngx-sdk`` 0.0.0, replacing an earlier one.

    Args:
        directory: The directory to write it to.
        *modules: The empty modules it ships next to ``pngx_sdk`` itself.

    Returns:
        The sdist's path, which is the same for every set of modules.
    """
    sources = {
        "PKG-INFO": _PKG_INFO,
        "WHEEL": _WHEEL,
        "pyproject.toml": _PYPROJECT,
        "tiny_backend.py": _BACKEND,
        "pngx_sdk/__init__.py": "",
        **{f"pngx_sdk/{module}.py": "" for module in modules},
    }
    sdist = directory / f"{_ROOT}.tar.gz"
    with tarfile.open(sdist, "w:gz", encoding="utf-8") as archive:
        for name, text in sources.items():
            content = text.encode("utf-8")
            member = tarfile.TarInfo(f"{_ROOT}/{name}")
            member.size = len(content)
            archive.addfile(member, io.BytesIO(content))
    return sdist
