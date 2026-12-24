"""Guards for the publication design system and the single site-name setting."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = ROOT / "docs" / "css"

TOKENS = {
    "--paper": "#f8f7f4",
    "--ink": "#0b132b",
    "--muted": "#667085",
    "--rule": "#e2e8f0",
    "--navy": "#0b132b",
    "--accent": "#1d4ed8",
    "--amber": "#b45309",
}

SOURCE_SUFFIXES = {".css", ".html", ".js", ".py", ".svg", ".md"}
BANNED = ("coming soon", "beta soon", "launching soon", "sign up", "arbitration")


def _site_name() -> str:
    text = (ROOT / "docs" / "js" / "config.js").read_text(encoding="utf-8")
    found = re.findall(r'name:\s*"([^"]+)"', text)
    assert found == [found[0]]
    assert found[0].strip()
    return found[0]


def test_tokens_match_the_brand_palette() -> None:
    text = (CSS / "tokens.css").read_text(encoding="utf-8")
    for name, value in TOKENS.items():
        assert f"{name}: {value};" in text
    assert '[data-theme="dark"]' in text


def test_public_stylesheet_imports_the_layers() -> None:
    text = (CSS / "site.css").read_text(encoding="utf-8")
    layers = (
        "tokens.css",
        "base.css",
        "chrome.css",
        "components.css",
        "visuals.css",
        "home.css",
        "pages.css",
    )
    for layer in layers:
        assert layer in text


def test_fonts_are_self_hosted_under_the_ofl() -> None:
    fonts = CSS / "fonts"
    for filename in (
        "newsreader-latin-opsz-normal.woff2",
        "newsreader-latin-opsz-italic.woff2",
        "source-sans-3-latin-wght-normal.woff2",
        "source-sans-3-latin-wght-italic.woff2",
        "Inter-Regular.woff2",
        "Inter-Medium.woff2",
        "Inter-SemiBold.woff2",
        "Inter-Bold.woff2",
        "OFL.txt",
    ):
        assert (fonts / filename).is_file()
    license_text = (fonts / "OFL.txt").read_text(encoding="utf-8")
    assert "SIL OPEN FONT LICENSE" in license_text
    base = (CSS / "base.css").read_text(encoding="utf-8")
    assert 'font-family: "Newsreader"' in base
    assert 'font-family: "Inter"' in base
    assert 'font-family: "Source Sans 3"' in base


def test_mark_is_a_civic_building() -> None:
    mark = (ROOT / "docs" / "assets" / "brand" / "mark.svg").read_text(encoding="utf-8")
    assert "#0b132b" in mark
    assert "#9d2936" not in mark.lower()
    favicon = (ROOT / "docs" / "favicon.svg").read_text(encoding="utf-8")
    assert "#9d2936" not in favicon.lower()


def test_theme_toggle_persists_choice() -> None:
    theme = (ROOT / "docs" / "js" / "theme.js").read_text(encoding="utf-8")
    chrome = (ROOT / "docs" / "js" / "chrome.js").read_text(encoding="utf-8")
    assert "localStorage" in theme
    assert "theme" in theme
    assert "gw-theme" in chrome
    home = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    assert "js/theme.js" in home
    assert "js/chrome.js" in home


def test_party_chips_share_one_neutral_treatment() -> None:
    css = (CSS / "components.css").read_text(encoding="utf-8")
    assert ".party,\n.party-d,\n.party-r,\n.party-i" in css
    for banned in ("#9d2936", "#ff0000", "#0000ff", "#1d4ed8", "#b91c1c"):
        assert banned not in css.lower()


def test_site_name_lives_only_in_config() -> None:
    name = _site_name()
    roots = [
        CSS,
        ROOT / "docs" / "assets" / "brand",
        ROOT / "docs" / "partials",
        ROOT / "scripts" / "og",
        ROOT / "docs" / "js" / "common.js",
    ]
    offenders: list[str] = []
    for root in roots:
        paths = [root] if root.is_file() else list(root.rglob("*")) if root.exists() else []
        for path in paths:
            if not path.is_file() or path.suffix.lower() not in SOURCE_SUFFIXES:
                continue
            if "fonts" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            if name in text:
                offenders.append(str(path.relative_to(ROOT)))
    assert offenders == []


def test_new_design_sources_skip_teaser_and_arbitration_copy() -> None:
    roots = [CSS, ROOT / "docs" / "assets" / "brand", ROOT / "docs" / "partials"]
    for root in roots:
        if not root.exists():
            continue
        for path in root.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in {".css", ".html", ".svg", ".md"}:
                continue
            if "fonts" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore").lower()
            for phrase in BANNED:
                assert phrase not in text, f"{path} contains {phrase}"
