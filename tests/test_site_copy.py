"""Public pages must not carry teaser wording.

Banned on every file Pages can serve outside the record dumps: "coming soon",
"beta soon", "launching", and "planned". Feed JSON under docs/data is a record,
not site copy, and is not scanned.
"""

import re
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"

# Flexible whitespace so a newline cannot hide a phrase.
BANNED: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"coming\s+soon", re.IGNORECASE), "coming soon"),
    (re.compile(r"beta\s+soon", re.IGNORECASE), "beta soon"),
    (re.compile(r"\blaunching\b", re.IGNORECASE), "launching"),
    (re.compile(r"\bplanned\b", re.IGNORECASE), "planned"),
)

PUBLIC_SUFFIXES = {".html", ".js", ".md", ".svg", ".txt", ".css"}
ARBITRATION = re.compile(r"\barbitration\b", re.IGNORECASE)


def public_copy_files() -> list[Path]:
    files: list[Path] = []
    for path in DOCS.rglob("*"):
        if not path.is_file():
            continue
        if "data" in path.relative_to(DOCS).parts:
            continue
        if path.suffix.lower() in PUBLIC_SUFFIXES:
            files.append(path)
    return sorted(files)


_SHOWN_ATTR = re.compile(
    r"""\b(?:placeholder|value|alt|title|aria-label)\s*=\s*(['"])(.*?)\1""",
    re.IGNORECASE | re.DOTALL,
)


def normalize_copy(text: str) -> str:
    extras: list[str] = []

    def replace(match: re.Match[str]) -> str:
        extras.extend(value for _quote, value in _SHOWN_ATTR.findall(match.group(0)))
        return " "

    stripped = re.sub(r"<[^>]+>", replace, text)
    return unescape(stripped + "\n" + "\n".join(extras))


def teaser_hits(text: str) -> list[tuple[int, str]]:
    normalized = normalize_copy(text)
    hits: list[tuple[int, str]] = []
    for pattern, label in BANNED:
        for match in pattern.finditer(normalized):
            line = normalized[: match.start()].count("\n") + 1
            hits.append((line, label))
    return hits


def test_teaser_phrase_is_detected() -> None:
    hits = teaser_hits("<p>Accounts are planned. Launching next month.</p>")
    labels = {label for _line, label in hits}
    assert "planned" in labels
    assert "launching" in labels
    assert teaser_hits("<p>Sources are Congress.gov.</p>") == []
    assert teaser_hits("coming&nbsp;soon")
    assert teaser_hits("coming <em>soon</em>")
    assert teaser_hits("beta\nsoon")
    assert teaser_hits('<button title="coming soon">Go</button>')


def test_public_pages_have_no_teaser_wording() -> None:
    failures: list[str] = []
    files = public_copy_files()
    assert files, "expected public files under docs/"
    for path in files:
        text = path.read_text(encoding="utf-8")
        for line, label in teaser_hits(text):
            failures.append(f"{path.relative_to(ROOT)}:{line}: {label}")
    assert failures == [], "teaser wording on a public page:\n" + "\n".join(failures)


def test_public_pages_have_no_arbitration_language() -> None:
    """Disputes go to courts. Arbitration wording stays off the public site."""
    failures: list[str] = []
    for path in public_copy_files():
        text = normalize_copy(path.read_text(encoding="utf-8"))
        match = ARBITRATION.search(text)
        if match:
            line = text[: match.start()].count("\n") + 1
            failures.append(f"{path.relative_to(ROOT)}:{line}")
    assert failures == [], "arbitration language on a public page:\n" + "\n".join(failures)
