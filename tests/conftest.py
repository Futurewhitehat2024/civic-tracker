"""Load this repo's platform package without dropping the stdlib platform module."""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

_loaded = sys.modules.get("platform")
if _loaded is not None and not hasattr(_loaded, "__path__"):
    sys.modules["stdlib_platform"] = _loaded
    del sys.modules["platform"]

import platform as _govwatcher_platform  # noqa: E402

if not callable(getattr(_govwatcher_platform, "python_version", None)):
    raise RuntimeError("platform package did not keep the stdlib API")
