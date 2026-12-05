"""Make the site package importable when the stdlib platform module was cached first."""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_root = str(_ROOT)
if _root in sys.path:
    sys.path.remove(_root)
sys.path.insert(0, _root)

_cached = sys.modules.get("platform")
_cached_file = getattr(_cached, "__file__", "") or ""
if _cached is not None and not _cached_file.startswith(_root):
    del sys.modules["platform"]

_scripts = str(_ROOT / "scripts")
if _scripts not in sys.path:
    sys.path.insert(0, _scripts)
