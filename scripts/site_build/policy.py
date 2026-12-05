"""Source licensing and the kill switch for distribution pages."""

import json
from pathlib import Path
from urllib.parse import urlparse


def load_policy(path: Path) -> dict:
    """Return a fresh policy dict. Callers may toggle a source off."""
    return json.loads(path.read_text(encoding="utf-8"))


def source_entry(policy: dict, source: str) -> dict:
    entry = policy.get("sources", {}).get(source)
    if isinstance(entry, dict):
        return entry
    return {}


def source_enabled(policy: dict, source: str) -> bool:
    entry = source_entry(policy, source)
    if not entry:
        return True
    return bool(entry.get("enabled", True))


def safe_http_url(url: object) -> str | None:
    if not isinstance(url, str) or not url:
        return None
    try:
        parsed = urlparse(url)
    except ValueError:
        return None
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        return url
    return None


def absolute_url(policy: dict, *parts: str) -> str:
    origin = str(policy.get("site_origin", "")).rstrip("/")
    base = str(policy.get("base_path", "/")).strip("/")
    tail = "/".join(part.strip("/") for part in parts if part)
    if base:
        return f"{origin}/{base}/{tail}"
    return f"{origin}/{tail}"
