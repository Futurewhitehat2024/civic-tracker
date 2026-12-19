"""Canonical, description, Open Graph, robots, and sitemap use one site origin."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
INTEL_PREFIXES = ("briefs/", "forecasts/", "reports/", "watch/", "eo/")


def _config(key: str) -> str:
    text = (DOCS / "js" / "config.js").read_text(encoding="utf-8")
    match = re.search(rf'{key}:\s*"([^"]+)"', text)
    assert match, f"docs/js/config.js must set {key}"
    return match.group(1)


def _intel_on() -> bool:
    text = (DOCS / "js" / "flags.js").read_text(encoding="utf-8")
    return '"intelProducts": true' in text


def _pages() -> list[Path]:
    return [
        path
        for path in sorted(DOCS.rglob("*.html"))
        if "partials" not in path.relative_to(DOCS).parts
    ]


def _canonical(origin: str, rel: str) -> str:
    if rel == "index.html":
        return origin.rstrip("/") + "/"
    return origin.rstrip("/") + "/" + rel


def test_pages_carry_canonical_description_and_open_graph() -> None:
    origin = _config("siteOrigin")
    brand = _config("name")
    intel_on = _intel_on()
    assert origin == "https://govwatcher.pages.dev"
    for path in _pages():
        rel = path.relative_to(DOCS).as_posix()
        html = path.read_text(encoding="utf-8")
        url = _canonical(origin, rel)
        assert f'<link rel="canonical" href="{url}">' in html, rel
        assert 'name="description"' in html, rel
        assert f'property="og:url" content="{url}"' in html, rel
        assert 'property="og:title"' in html, rel
        assert 'property="og:description"' in html, rel
        assert "futurewhitehat2024.github.io/civic-tracker" not in html, rel
        if rel.startswith("r/"):
            continue
        assert html.count("<!-- seo:start -->") == 1, rel
        assert f'property="og:site_name" content="{brand}"' in html, rel
        noindex = (not intel_on) and rel.startswith(INTEL_PREFIXES)
        if noindex:
            assert 'name="robots" content="noindex"' in html, rel
        else:
            assert 'content="noindex"' not in html, rel


def test_robots_and_sitemap_match_the_site_origin() -> None:
    origin = _config("siteOrigin").rstrip("/")
    robots = (DOCS / "robots.txt").read_text(encoding="utf-8")
    sitemap = (DOCS / "sitemap.xml").read_text(encoding="utf-8")
    assert f"Sitemap: {origin}/sitemap.xml" in robots
    assert "Allow: /" in robots
    intel_on = _intel_on()
    for path in _pages():
        rel = path.relative_to(DOCS).as_posix()
        url = _canonical(origin, rel)
        listed = f"<loc>{url}</loc>" in sitemap
        hidden = (not intel_on) and rel.startswith(INTEL_PREFIXES)
        if hidden:
            assert not listed, rel
            assert f"Disallow: /{rel.split('/', 1)[0]}/" in robots, rel
        else:
            assert listed, rel
            assert (DOCS / rel).is_file()
