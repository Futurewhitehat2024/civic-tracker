"""Account platform.

This directory is the product package ``platform``. Python also ships a standard
library module by that name. On import, that module's public names are copied
here so ``platform.system()`` keeps working and ``platform.auth`` is this package.
"""

from __future__ import annotations

import importlib.util
import sysconfig
from pathlib import Path


def _export_stdlib() -> None:
    stdlib_path = Path(sysconfig.get_path("stdlib")) / "platform.py"
    spec = importlib.util.spec_from_file_location("_stdlib_platform_copy", stdlib_path)
    if spec is None or spec.loader is None:
        return
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for name, value in vars(module).items():
        if name.startswith("_"):
            continue
        globals().setdefault(name, value)


_export_stdlib()
