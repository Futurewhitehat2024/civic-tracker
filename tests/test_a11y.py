"""WCAG 2.1 AA structural checks that do not depend on a browser."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
TOKENS = DOCS / "css" / "tokens.css"
VOID = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "source",
    "track",
    "wbr",
}


def _pages() -> list[Path]:
    return [
        path
        for path in sorted(DOCS.rglob("*.html"))
        if "partials" not in path.relative_to(DOCS).parts
    ]


def _intel_off_page(html: str) -> bool:
    return 'data-intel-page="' in html and re.search(r"<main\b[^>]*\bhidden\b", html) is not None


class _Audit(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: set[str] = set()
        self.label_for: set[str] = set()
        self.controls: list[tuple[str, dict[str, str], tuple[str, ...]]] = []
        self.images_missing_alt: list[str] = []
        self.stack: list[str] = []
        self.h1 = 0
        self.main = 0
        self.skip_targets: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {key: "" if value is None else value for key, value in attrs}
        if attr.get("id"):
            self.ids.add(attr["id"])
        if tag == "label" and attr.get("for"):
            self.label_for.add(attr["for"])
        if tag == "h1":
            self.h1 += 1
        if tag == "main":
            self.main += 1
        if tag == "img" and "alt" not in attr:
            self.images_missing_alt.append(attr.get("src", "img"))
        if tag == "a" and attr.get("href", "").startswith("#") and "skip" in attr.get("class", ""):
            self.skip_targets.append(attr["href"][1:])
        if tag in {"input", "select", "textarea"} and attr.get("type") not in {
            "hidden",
            "submit",
            "button",
        }:
            self.controls.append((tag, attr, tuple(self.stack)))
        if tag not in VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in self.stack:
            while self.stack:
                if self.stack.pop() == tag:
                    break


def _audit(html: str) -> _Audit:
    parser = _Audit()
    parser.feed(html)
    return parser


def test_pages_have_language_title_landmark_and_heading() -> None:
    failures: list[str] = []
    for path in _pages():
        html = path.read_text(encoding="utf-8")
        rel = path.relative_to(DOCS).as_posix()
        audit = _audit(html)
        if 'lang="en"' not in html:
            failures.append(f"{rel}: missing lang")
        if "<title>" not in html:
            failures.append(f"{rel}: missing title")
        if audit.main != 1:
            failures.append(f"{rel}: expected one main, found {audit.main}")
        if not _intel_off_page(html) and audit.h1 != 1:
            failures.append(f"{rel}: expected one h1, found {audit.h1}")
        for target in audit.skip_targets:
            if target not in audit.ids:
                failures.append(f"{rel}: skip link target #{target} is missing")
        if audit.images_missing_alt:
            failures.append(f"{rel}: image missing alt")
        for tag, attr, stack in audit.controls:
            labeled = (
                (attr.get("id") and attr["id"] in audit.label_for)
                or "label" in stack
                or attr.get("aria-label")
                or attr.get("aria-labelledby")
            )
            if not labeled:
                failures.append(f"{rel}: {tag} has no label")
    assert failures == [], "accessibility structure:\n" + "\n".join(failures)


def _channel(value: int) -> float:
    scaled = value / 255
    if scaled <= 0.04045:
        return scaled / 12.92
    return ((scaled + 0.055) / 1.055) ** 2.4


def _luminance(color: str) -> float:
    raw = color.lstrip("#")
    red, green, blue = int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16)
    return 0.2126 * _channel(red) + 0.7152 * _channel(green) + 0.0722 * _channel(blue)


def _contrast(foreground: str, background: str) -> float:
    lighter, darker = sorted((_luminance(foreground), _luminance(background)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def test_text_tokens_meet_wcag_aa_contrast() -> None:
    css = TOKENS.read_text(encoding="utf-8")
    root = re.search(r":root\s*\{(.*?)\}", css, flags=re.DOTALL)
    assert root, "tokens.css must declare a :root palette"
    colors = dict(re.findall(r"--([a-z-]+):\s*(#[0-9a-fA-F]{6})", root.group(1)))
    pairs = (
        ("ink", "paper"),
        ("muted", "paper"),
        ("accent", "paper"),
        ("navy", "paper"),
        ("on-navy", "navy"),
        ("ink", "card"),
        ("muted", "card"),
    )
    failures = []
    for foreground, background in pairs:
        ratio = _contrast(colors[foreground], colors[background])
        if ratio < 4.5:
            failures.append(f"{foreground} on {background}: {ratio:.2f}")
    assert failures == [], "contrast below 4.5:1:\n" + "\n".join(failures)
