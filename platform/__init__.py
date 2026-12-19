"""Server package for this site.

The standard library already has a module named platform. This file loads that
module from its real path and re-exports its public names, so platform.system()
keeps working while platform.alerts and platform.notify stay importable.
"""

from __future__ import annotations

import importlib.util
import sysconfig
from pathlib import Path

_stdlib_path = Path(sysconfig.get_path("stdlib")) / "platform.py"
_spec = importlib.util.spec_from_file_location("_govwatcher_stdlib_platform", _stdlib_path)
if _spec is None or _spec.loader is None:
    raise ImportError(f"standard library platform module is not at {_stdlib_path}")
_stdlib = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_stdlib)

for _name, _value in vars(_stdlib).items():
    if _name.startswith("_"):
        continue
    globals()[_name] = _value
