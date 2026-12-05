"""Production pages must not show a call to action for a flag that is off.

`platform/flags.json` is the server source of truth. `docs/js/flags.js` must
publish the same values as `window.CIVIC_FLAGS`. A missing flag is off.
"""

import json
import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FLAGS_PATH = ROOT / "platform" / "flags.json"
CLIENT_FLAGS = ROOT / "docs" / "js" / "flags.js"
DOCS = ROOT / "docs"

# Phrases that advertise a product surface. They fail while that flag is not true.
FLAG_PHRASES: dict[str, tuple[re.Pattern[str], ...]] = {
    "alerts": (
        re.compile(r"\bget alerts?\b", re.IGNORECASE),
        re.compile(r"\bemail alerts?\b", re.IGNORECASE),
        re.compile(r"\btext alerts?\b", re.IGNORECASE),
        re.compile(r"\balert me\b", re.IGNORECASE),
        re.compile(r"\bnotify me\b", re.IGNORECASE),
    ),
    "digests": (
        re.compile(r"\bdaily digest\b", re.IGNORECASE),
        re.compile(r"\bemail digest\b", re.IGNORECASE),
    ),
    "push": (
        re.compile(r"\bpush notifications?\b", re.IGNORECASE),
        re.compile(r"\benable notifications\b", re.IGNORECASE),
    ),
    "accounts": (
        re.compile(r"\bsign up\b", re.IGNORECASE),
        re.compile(r"\bcreate an account\b", re.IGNORECASE),
        re.compile(r"\blog in\b", re.IGNORECASE),
        re.compile(r"\bsign in\b", re.IGNORECASE),
    ),
    "api": (
        re.compile(r"\bget an api key\b", re.IGNORECASE),
        re.compile(r"\bapi pricing\b", re.IGNORECASE),
    ),
    "archiveSearch": (re.compile(r"\bsaved search(?:es)?\b", re.IGNORECASE),),
    "billing": (
        re.compile(r"\bpricing\b", re.IGNORECASE),
        re.compile(r"\bper month\b", re.IGNORECASE),
        re.compile(r"\bupgrade to\b", re.IGNORECASE),
        re.compile(r"\$\d+(?:\.\d{2})?\s*/\s*(?:mo|month|yr|year)\b", re.IGNORECASE),
    ),
    "widgets": (
        re.compile(r"\bembed this\b", re.IGNORECASE),
        re.compile(r"\bshare card\b", re.IGNORECASE),
    ),
}

VOID_TAGS = {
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


class _Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._stack: list[dict] = []
        self.flagged: list[dict] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._open(tag, attrs, void=tag.lower() in VOID_TAGS)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._open(tag, attrs, void=True)

    def handle_data(self, data: str) -> None:
        if self._stack:
            self._stack[-1]["text"].append(data)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        while self._stack:
            node = self._stack.pop()
            self._finish(node)
            if node["tag"] == tag:
                return

    def close(self) -> None:
        super().close()
        while self._stack:
            self._finish(self._stack.pop())

    def _open(self, tag: str, attrs: list[tuple[str, str | None]], *, void: bool) -> None:
        attr = {key.lower(): "" if value is None else value for key, value in attrs}
        parent = self._stack[-1] if self._stack else None
        hidden = bool(parent and parent["hidden"])
        if tag.lower() in {"script", "style", "template", "noscript"}:
            hidden = True
        if "hidden" in attr or attr.get("aria-hidden", "").lower() == "true":
            hidden = True
        style = attr.get("style", "").lower().replace(" ", "")
        if "display:none" in style or "visibility:hidden" in style:
            hidden = True
        node = {
            "tag": tag.lower(),
            "hidden": hidden,
            "own_flag": attr.get("data-flag") or None,
            "text": [],
        }
        if void:
            self._finish(node)
            return
        self._stack.append(node)

    def _finish(self, node: dict) -> None:
        if node["own_flag"]:
            self.flagged.append(node)


def load_server_flags() -> dict[str, bool]:
    payload = json.loads(FLAGS_PATH.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or not payload:
        raise AssertionError("platform/flags.json must be a non-empty object")
    for key, value in payload.items():
        if not isinstance(key, str) or not isinstance(value, bool):
            raise AssertionError(f"flag {key!r} must be a boolean")
    return payload


def load_client_flags(source: str | None = None) -> dict[str, bool]:
    text = source if source is not None else CLIENT_FLAGS.read_text(encoding="utf-8")
    match = re.search(r"window\.CIVIC_FLAGS\s*=\s*(\{.*?\})\s*;", text, re.DOTALL)
    if not match:
        raise AssertionError("docs/js/flags.js must assign window.CIVIC_FLAGS")
    payload = json.loads(match.group(1))
    if not isinstance(payload, dict):
        raise AssertionError("window.CIVIC_FLAGS must be an object")
    return payload


def is_on(flags: dict[str, bool], name: str) -> bool:
    return flags.get(name) is True


def flag_findings(html: str, flags: dict[str, bool]) -> list[str]:
    parser = _Page()
    parser.feed(html)
    parser.close()
    findings: list[str] = []
    if "data-flag" in html and "js/flags.js" not in html:
        findings.append("a page with data-flag must load js/flags.js")
    for node in parser.flagged:
        name = str(node["own_flag"])
        if is_on(flags, name):
            continue
        if not node["hidden"]:
            findings.append(f"data-flag={name} is visible while that flag is off")
    findings.extend(phrase_findings(html, flags))
    return findings


def phrase_findings(text: str, flags: dict[str, bool]) -> list[str]:
    findings: list[str] = []
    for name, patterns in FLAG_PHRASES.items():
        if is_on(flags, name):
            continue
        for pattern in patterns:
            match = pattern.search(text)
            if match:
                line = text[: match.start()].count("\n") + 1
                findings.append(f"line {line}: {name} is off but copy matches {pattern.pattern}")
    return findings


def test_server_and_client_flags_match() -> None:
    server = load_server_flags()
    client = load_client_flags()
    assert client == server
    source = CLIENT_FLAGS.read_text(encoding="utf-8")
    assert "window.civicFlag" in source
    assert "=== true" in source


def test_missing_flag_is_off() -> None:
    assert is_on({"alerts": False}, "alerts") is False
    assert is_on({"alerts": True}, "alerts") is True
    assert is_on({}, "alerts") is False


def test_visible_off_flag_is_rejected() -> None:
    html = '<script src="js/flags.js"></script><p data-flag="alerts">Follow filings</p>'
    findings = flag_findings(html, {"alerts": False})
    assert any("data-flag=alerts" in item for item in findings)


def test_hidden_off_flag_mount_is_allowed() -> None:
    html = '<script src="js/flags.js"></script><p data-flag="alerts" hidden>Follow filings</p>'
    assert flag_findings(html, {"alerts": False}) == []


def test_off_flag_phrase_is_rejected_even_when_hidden() -> None:
    html = '<p hidden>Get alerts</p>'
    findings = phrase_findings(html, {"alerts": False})
    assert findings
    assert phrase_findings(html, {"alerts": True}) == []


def test_flag_without_script_is_rejected() -> None:
    html = '<p data-flag="billing" hidden>Rates</p>'
    assert any("js/flags.js" in item for item in flag_findings(html, {"billing": False}))


def test_phrase_registry_covers_only_known_flags() -> None:
    flags = load_server_flags()
    missing = sorted(set(FLAG_PHRASES) - set(flags))
    assert missing == [], f"phrase list names flags missing from platform/flags.json: {missing}"


def test_production_pages_hide_off_features() -> None:
    flags = load_server_flags()
    failures: list[str] = []
    for path in sorted(DOCS.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix.lower() not in {".html", ".js"}:
            continue
        if "data" in path.relative_to(DOCS).parts:
            continue
        text = path.read_text(encoding="utf-8")
        if path.suffix.lower() == ".html":
            found = flag_findings(text, flags)
        else:
            found = phrase_findings(text, flags)
        for item in found:
            failures.append(f"{path.relative_to(ROOT)}: {item}")
    assert failures == [], "off-flag call to action:\n" + "\n".join(failures)
