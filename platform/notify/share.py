"""Copy and a link. This does not post anywhere."""

from __future__ import annotations

from dataclasses import dataclass

from platform.brand import site_name


@dataclass(frozen=True, slots=True)
class ShareKit:
    text: str
    deep_link: str
    site_name: str


def share_kit(*, what_changed: str, source: str, as_of: str, url: str) -> ShareKit:
    if not url.startswith("https://"):
        raise ValueError("the share link must be an https URL")
    name = site_name()
    text = f"{what_changed}\nSource: {source}, as of {as_of}\n{url}"
    return ShareKit(text=text, deep_link=url, site_name=name)
