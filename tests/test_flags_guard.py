"""Production pages must not show a call to action for a flag that is off.

`platform/flags.json` is the server source of truth. `docs/js/flags.js` must
publish the same values as `window.CIVIC_FLAGS`. A missing flag is off.
"""

import json
import platform
import re
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FLAGS_PATH = ROOT / "platform" / "flags.json"
CLIENT_FLAGS = ROOT / "docs" / "js" / "flags.js"
DOCS = ROOT / "docs"

# Phrases that advertise a product surface. They fail while that flag is not true.
# Whitespace may include tags and non-breaking spaces; see normalize_copy.
# Bare legislative words ("drug pricing", "log in to Senate eFD") are not CTAs.
FLAG_PHRASES: dict[str, tuple[re.Pattern[str], ...]] = {
    "alerts": (
        re.compile(r"\bget\s+alerts?\b", re.IGNORECASE),
        re.compile(r"\bemail\s+alerts?\b", re.IGNORECASE),
        re.compile(r"\btext\s+alerts?\b", re.IGNORECASE),
        re.compile(r"\balert\s+me\b", re.IGNORECASE),
        re.compile(r"\bnotify\s+me\b", re.IGNORECASE),
        re.compile(r"\bsubscribe\b", re.IGNORECASE),
    ),
    "digests": (
        re.compile(r"\bdaily\s+digest\b", re.IGNORECASE),
        re.compile(r"\bemail\s+digest\b", re.IGNORECASE),
    ),
    "push": (
        re.compile(r"\bpush\s+notifications?\b", re.IGNORECASE),
        re.compile(r"\benable\s+notifications\b", re.IGNORECASE),
    ),
    "accounts": (
        re.compile(r"\bsign[\s-]*up\b", re.IGNORECASE),
        re.compile(r"\bcreate\s+(?:an?\s+)?account\b", re.IGNORECASE),
    ),
    "api": (
        re.compile(r"\bget\s+an\s+api\s+key\b", re.IGNORECASE),
        re.compile(r"\bapi\s+pricing\b", re.IGNORECASE),
    ),
    "archiveSearch": (re.compile(r"\bsaved\s+search(?:es)?\b", re.IGNORECASE),),
    "billing": (
        re.compile(r"\b(?:see|view|our)\s+pricing\b", re.IGNORECASE),
        re.compile(r"\bpricing\s+page\b", re.IGNORECASE),
        re.compile(r"\bper\s+month\b", re.IGNORECASE),
        re.compile(r"\bupgrade\s+to\b", re.IGNORECASE),
        re.compile(r"\$\d+(?:\.\d{2})?\s*/\s*(?:mo|month|yr|year)\b", re.IGNORECASE),
    ),
    "widgets": (
        re.compile(r"\bembed\s+this\b", re.IGNORECASE),
        re.compile(r"\bshare\s+card\b", re.IGNORECASE),
    ),
    "forecasts": (
        re.compile(r"\btrack\s+record\b", re.IGNORECASE),
        re.compile(r"\baccuracy\s+rate\b", re.IGNORECASE),
        re.compile(r"\bforecast\s+accuracy\b", re.IGNORECASE),
        re.compile(r"\bpercent\s+accurate\b", re.IGNORECASE),
    ),
    "peopleSearch": (
        re.compile(r"\bpeople\s+search\b", re.IGNORECASE),
        re.compile(r"\bperson\s+search\b", re.IGNORECASE),
    ),
}

# HTML5 start tags that close an open <p>. A following sibling must not inherit hidden.
CLOSES_P = {
    "address",
    "article",
    "aside",
    "blockquote",
    "details",
    "dialog",
    "div",
    "dl",
    "fieldset",
    "figcaption",
    "figure",
    "footer",
    "form",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "header",
    "hgroup",
    "hr",
    "main",
    "menu",
    "nav",
    "ol",
    "p",
    "pre",
    "section",
    "search",
    "table",
    "ul",
}
# A new tag closes these still-open elements. Otherwise a hidden <li> or <td>
# would swallow the next visible sibling when the end tag is omitted.
IMPLIED_CLOSE = {
    "li": {"li"},
    "dt": {"dt", "dd"},
    "dd": {"dt", "dd"},
    "td": {"td", "th"},
    "th": {"td", "th"},
    "tr": {"td", "th", "tr"},
    "option": {"option"},
    "optgroup": {"option", "optgroup"},
}
HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
PUBLIC_SUFFIXES = {".html", ".js", ".md", ".svg", ".txt", ".css"}
CLIENT_HELPER = re.compile(
    r"window\.civicFlag\s*=\s*function\s*\(\s*name\s*\)\s*\{\s*"
    r"var flags = window\.CIVIC_FLAGS \|\| \{\};\s*"
    r"return flags\[name\] === true;\s*\};",
    re.DOTALL,
)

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
        self.script_srcs: list[str] = []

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
        tag = tag.lower()
        self._implied_close(tag)
        attr = {key.lower(): "" if value is None else value for key, value in attrs}
        parent = self._stack[-1] if self._stack else None
        hidden = bool(parent and parent["hidden"])
        # <template> is not painted. <noscript> is painted when JavaScript is off.
        # aria-hidden removes the node from the accessibility tree and still shows it.
        if tag in {"script", "style", "template"}:
            hidden = True
        if "hidden" in attr:
            hidden = True
        style = attr.get("style", "").lower().replace(" ", "")
        if "display:none" in style or "visibility:hidden" in style:
            hidden = True
        own_flag = None
        if "data-flag" in attr:
            own_flag = attr["data-flag"] or "unknown"
        if tag == "script" and attr.get("src"):
            src = attr["src"].strip().split("#", 1)[0].split("?", 1)[0]
            self.script_srcs.append(src)
        node = {
            "tag": tag,
            "hidden": hidden,
            "own_flag": own_flag,
            "text": [],
        }
        if void:
            self._finish(node)
            return
        self._stack.append(node)

    def _implied_close(self, tag: str) -> None:
        if self._stack and self._stack[-1]["tag"] == "p" and tag in CLOSES_P:
            self._finish(self._stack.pop())
        if tag in HEADINGS and self._stack and self._stack[-1]["tag"] in HEADINGS:
            self._finish(self._stack.pop())
        targets = IMPLIED_CLOSE.get(tag)
        if not targets:
            return
        while self._stack and self._stack[-1]["tag"] in targets:
            self._finish(self._stack.pop())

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


_SHOWN_ATTR = re.compile(
    r"""\b(?:placeholder|value|alt|title|aria-label)\s*=\s*(['"])(.*?)\1""",
    re.IGNORECASE | re.DOTALL,
)


def _is_flags_script(src: str) -> bool:
    if "://" in src:
        return False
    path = src.split("?", 1)[0].split("#", 1)[0]
    return path == "js/flags.js" or path.endswith("/js/flags.js")


def normalize_copy(text: str) -> str:
    """Keep visible attribute text, then drop tags and decode entities."""
    extras: list[str] = []

    def replace(match: re.Match[str]) -> str:
        extras.extend(value for _quote, value in _SHOWN_ATTR.findall(match.group(0)))
        return " "

    stripped = re.sub(r"<[^>]+>", replace, text)
    return unescape(stripped + "\n" + "\n".join(extras))


def flag_findings(html: str, flags: dict[str, bool]) -> list[str]:
    parser = _Page()
    parser.feed(html)
    parser.close()
    findings: list[str] = []
    loaded = any(_is_flags_script(src) for src in parser.script_srcs)
    if parser.flagged and not loaded:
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
    normalized = normalize_copy(text)
    for name, patterns in FLAG_PHRASES.items():
        if is_on(flags, name):
            continue
        for pattern in patterns:
            match = pattern.search(normalized)
            if match:
                line = normalized[: match.start()].count("\n") + 1
                findings.append(f"line {line}: {name} is off but copy matches {pattern.pattern}")
    return findings


def test_server_and_client_flags_match() -> None:
    server = load_server_flags()
    client = load_client_flags()
    assert client == server
    source = CLIENT_FLAGS.read_text(encoding="utf-8")
    assert CLIENT_HELPER.search(source)
    assert len(re.findall(r"window\.CIVIC_FLAGS\s*=", source)) == 1
    assert re.search(r"CIVIC_FLAGS\s*\.\s*[A-Za-z_]+\s*=", source) is None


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
        if path.suffix.lower() not in PUBLIC_SUFFIXES:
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


def test_markup_cannot_hide_an_off_flag_phrase() -> None:
    flags = {"alerts": False, "accounts": False}
    samples = [
        "Get\nalerts",
        "Get  alerts",
        "Get <span>alerts</span>",
        "Get&nbsp;alerts",
        "Subscribe",
        "Signup",
        "Sign-up",
    ]
    for sample in samples:
        assert phrase_findings(sample, flags), sample


def test_legislative_pricing_word_is_not_a_billing_cta() -> None:
    text = "The committee marked up the drug pricing bill."
    assert phrase_findings(text, {"billing": False}) == []
    assert phrase_findings("See our pricing page.", {"billing": False})


def test_aria_hidden_and_noscript_still_count_as_visible() -> None:
    flags = {"billing": False, "accounts": False}
    aria = (
        '<script src="js/flags.js"></script>'
        '<p data-flag="billing" aria-hidden="true">Choose a plan</p>'
    )
    noscript = (
        '<script src="js/flags.js"></script>'
        '<noscript><form data-flag="accounts">Join the mailing list</form></noscript>'
    )
    assert any("data-flag=billing" in item for item in flag_findings(aria, flags))
    assert any("data-flag=accounts" in item for item in flag_findings(noscript, flags))


def test_implied_end_tag_does_not_keep_a_sibling_hidden() -> None:
    flags = {"billing": False}
    paragraph = (
        '<script src="js/flags.js"></script>'
        '<p hidden>note<p data-flag="billing">Choose a plan</p>'
    )
    heading = (
        '<script src="js/flags.js"></script>'
        "<h1 hidden>Title<h2 data-flag=\"billing\">Choose a plan</h2>"
    )
    assert any("data-flag=billing" in item for item in flag_findings(paragraph, flags))
    assert any("data-flag=billing" in item for item in flag_findings(heading, flags))


def test_hidden_parent_still_hides_a_real_child() -> None:
    html = (
        '<script src="js/flags.js"></script>'
        '<div hidden><p data-flag="alerts">Follow filings</p></div>'
    )
    assert flag_findings(html, {"alerts": False}) == []


def test_boolean_data_flag_is_an_unknown_off_flag() -> None:
    html = '<script src="js/flags.js"></script><p data-flag>Hello</p>'
    assert any("data-flag=unknown" in item for item in flag_findings(html, {}))


def test_comment_does_not_count_as_the_flags_script() -> None:
    html = '<!-- js/flags.js --><p data-flag="alerts" hidden>Follow filings</p>'
    assert any("js/flags.js" in item for item in flag_findings(html, {"alerts": False}))


def test_platform_directory_does_not_shadow_stdlib() -> None:
    assert not (ROOT / "platform" / "__init__.py").exists()
    assert not list((ROOT / "platform").glob("*.py"))
    assert callable(platform.system)


def test_visible_attributes_cannot_hide_an_off_flag_phrase() -> None:
    flags = {"alerts": False, "accounts": False}
    samples = [
        '<input placeholder="Subscribe">',
        '<input type="submit" value="Sign up">',
        '<button aria-label="Get alerts">OK</button>',
        '<a title="Subscribe">Read</a>',
    ]
    for sample in samples:
        assert phrase_findings(sample, flags), sample


def test_omitted_list_and_table_end_tags_do_not_hide_a_flag() -> None:
    flags = {"billing": False}
    script = '<script src="js/flags.js"></script>'
    samples = [
        script + '<ul><li hidden>note<li data-flag="billing">Choose a plan</li></ul>',
        script + "<table><tr hidden><td>a<td>b<tr data-flag=\"billing\"><td>Choose a plan</table>",
        script + "<select><option hidden>a<option data-flag=\"billing\">Choose a plan</select>",
        script + '<p hidden>note<search data-flag="billing">Choose a plan</search>',
    ]
    for sample in samples:
        assert any("data-flag=billing" in item for item in flag_findings(sample, flags)), sample


def test_remote_or_lookalike_script_does_not_load_flags() -> None:
    html = (
        '<script src="https://evil.example/js/flags.js"></script>'
        '<p data-flag="alerts" hidden>Follow</p>'
    )
    assert any("js/flags.js" in item for item in flag_findings(html, {"alerts": False}))
    lookalike = (
        '<script src="notjs/flags.js"></script><p data-flag="alerts" hidden>Follow</p>'
    )
    assert any("js/flags.js" in item for item in flag_findings(lookalike, {"alerts": False}))
