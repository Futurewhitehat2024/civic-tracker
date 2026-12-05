"""Product package for the site's data services.

The directory name matches the layout in the build plan. Python also ships a
stdlib module named ``platform``, so this package re-exports that module's
public attributes. ``import platform; platform.python_version()`` keeps
working, and ``platform.geo`` / ``platform.flags`` are the product code.
"""

from __future__ import annotations

import sysconfig
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

_STDLIB_PATH = Path(sysconfig.get_path("stdlib")) / "platform.py"
_STDLIB_SPEC = spec_from_file_location("_govwatcher_stdlib_platform", _STDLIB_PATH)
if _STDLIB_SPEC is None or _STDLIB_SPEC.loader is None:
    raise ImportError("Could not load the standard-library platform module")
_STDLIB_PLATFORM = module_from_spec(_STDLIB_SPEC)
_STDLIB_SPEC.loader.exec_module(_STDLIB_PLATFORM)


def __getattr__(name: str) -> object:
    return getattr(_STDLIB_PLATFORM, name)


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(dir(_STDLIB_PLATFORM)))
