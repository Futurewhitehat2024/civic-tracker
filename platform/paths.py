"""Keep gated records out of the git checkout that GitHub Pages publishes."""

from __future__ import annotations

from pathlib import Path

from platform.errors import GatedDataError


def resolved_store(path: Path) -> Path:
    """Return an absolute store path, rejecting a path inside a git checkout."""
    resolved = path if path.is_absolute() else Path.cwd() / path
    resolved = resolved.resolve()
    assert_outside_repo(resolved)
    return resolved


def assert_outside_repo(path: Path) -> None:
    """Reject a store path that lives inside a git checkout."""
    resolved = path if path.is_absolute() else Path.cwd() / path
    resolved = resolved.resolve()
    for candidate in (resolved, *resolved.parents):
        if (candidate / ".git").exists():
            raise GatedDataError("gated account data cannot be stored inside the git checkout")
