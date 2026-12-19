"""Official Federal Register fields. Dates are copied, never estimated."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

from scrapers.feeds import official_day

_REGS_HOSTS = frozenset({"www.regulations.gov", "regulations.gov"})


def official_register_fields(raw: dict[str, Any]) -> dict[str, Any]:
    """Copy fields the payload actually contains.

    A missing key means the source has not been asked. Null means the source
    published no value. Neither case becomes a guessed date or link.
    """
    fields: dict[str, Any] = {}
    if "comments_close_on" in raw:
        fields["commentsCloseOn"] = official_day(raw.get("comments_close_on"))
    if "effective_on" in raw:
        fields["effectiveOn"] = official_day(raw.get("effective_on"))
    if "agencies" in raw:
        names, tags = agency_fields(raw.get("agencies"))
        fields["agencies"] = names
        fields["agencyTags"] = tags
    if "regulations_dot_gov_url" in raw:
        url = regulations_gov_link(raw.get("regulations_dot_gov_url"))
        if url:
            fields["regulationsGovUrl"] = url
    return fields


def agency_fields(agencies: object) -> tuple[list[str], list[str]]:
    if not isinstance(agencies, list):
        return [], []
    names: list[str] = []
    tags: list[str] = []
    seen_names: set[str] = set()
    seen_tags: set[str] = set()
    for agency in agencies:
        if not isinstance(agency, dict):
            continue
        name = agency.get("name") if isinstance(agency.get("name"), str) else None
        if not name and isinstance(agency.get("raw_name"), str):
            name = agency["raw_name"]
        slug = agency.get("slug") if isinstance(agency.get("slug"), str) else None
        if name and name.strip() and name.strip() not in seen_names:
            names.append(name.strip())
            seen_names.add(name.strip())
        if slug and slug.strip() and slug.strip() not in seen_tags:
            tags.append(slug.strip())
            seen_tags.add(slug.strip())
    return names, tags


def regulations_gov_link(value: object) -> str | None:
    """Keep an official regulations.gov URL. http is stored as https."""
    if not isinstance(value, str) or not value.strip():
        return None
    parts = urlsplit(value.strip())
    if parts.scheme not in {"http", "https"} or parts.netloc not in _REGS_HOSTS:
        return None
    query = f"?{parts.query}" if parts.query else ""
    return f"https://{parts.netloc}{parts.path}{query}"
