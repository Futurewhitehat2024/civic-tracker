"""Product rules that stay true while the matching features are off.

Signup is 18+ only. SMS, if it is ever sent, is capped and limited to daytime
in both New York and the recipient's local time. Individual FEC donor names
are not published. Legal pages stay marked DRAFT until counsel review.
Forecast claims and people-search copy are covered by the flag guard.
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
PLATFORM = ROOT / "platform"

DONOR_KEYS = {
    "contributor_name",
    "contributorName",
    "contributor_first_name",
    "contributor_last_name",
    "contributor_city",
    "contributor_street",
    "contributor_zip",
    "contributor_employer",
    "contributor_occupation",
    "donor_name",
    "donorName",
    "individual_name",
    "individualName",
}
AGE_GATE = re.compile(r"\b(?:at least 18|18\s*(?:\+|or older)|i am 18)\b", re.IGNORECASE)
SIGNUP = re.compile(
    r"\b(?:sign[\s-]*up|create\s+(?:an?\s+)?account)\b",
    re.IGNORECASE,
)
LEGAL_NAMES = {
    "privacy.html",
    "terms.html",
    "acceptable-use.html",
    "sms-terms.html",
    "aup.html",
}


def _load(name: str) -> dict:
    return json.loads((PLATFORM / name).read_text(encoding="utf-8"))


def _walk(value: object, found: list[str], path: str) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if key in DONOR_KEYS:
                found.append(f"{path}: {key}")
            _walk(item, found, path)
        return
    if isinstance(value, list):
        for item in value:
            _walk(item, found, path)


def age_gate_findings(text: str, accounts_on: bool) -> list[str]:
    if not accounts_on:
        return []
    if SIGNUP.search(text) and not AGE_GATE.search(text):
        return ["account creation needs an 18+ confirmation"]
    return []


def test_sms_policy_is_three_a_day_inside_both_daytime_windows() -> None:
    policy = _load("sms.json")
    assert policy["maxMessagesPer24Hours"] == 3
    assert policy["earliestHour"] == 8
    assert policy["latestHour"] == 20
    assert policy["zones"] == ["America/New_York", "recipient-local"]
    assert policy["mustPassEveryZone"] is True


def test_account_creation_requires_age_18() -> None:
    assert _load("accounts.json")["minimumAge"] == 18
    missing = "<form><button>Create an account</button></form>"
    assert age_gate_findings(missing, True)
    gated = missing + "<label><input type='checkbox' required> I am at least 18 years old</label>"
    assert age_gate_findings(gated, True) == []
    assert age_gate_findings(missing, False) == []


def test_disputes_are_in_court_without_arbitration() -> None:
    policy = _load("disputes.json")
    assert policy["forum"] == "courts"
    assert policy["arbitration"] is False


def test_published_feeds_have_no_individual_donor_fields() -> None:
    failures: list[str] = []
    data = DOCS / "data"
    for path in sorted(data.rglob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        _walk(payload, failures, str(path.relative_to(ROOT)))
    assert failures == [], "individual donor fields:\n" + "\n".join(failures)


def _without_generated_brand(text: str, brand: str) -> str:
    """Title and meta may repeat the config name. Body copy and scripts may not."""
    text = re.sub(r"<title\b[^>]*>.*?</title>", "", text, flags=re.DOTALL | re.IGNORECASE)
    kept: list[str] = []
    for line in text.splitlines(keepends=True):
        meta = re.search(
            r"<meta\b[^>]*\bcontent=(['\"])(.*?)\1",
            line,
            flags=re.IGNORECASE,
        )
        if meta and brand in meta.group(2):
            continue
        kept.append(line)
    return "".join(kept)


def test_brand_is_only_the_config_value() -> None:
    source = (DOCS / "js" / "config.js").read_text(encoding="utf-8")
    match = re.search(r'name:\s*"([^"]+)"', source)
    assert match, "docs/js/config.js must set name"
    brand = match.group(1)
    assert brand == "GovWatcher"
    leaked: list[str] = []
    for path in sorted(DOCS.rglob("*")):
        if not path.is_file() or path.name == "config.js":
            continue
        if "data" in path.relative_to(DOCS).parts:
            continue
        if path.suffix.lower() not in {".html", ".js", ".md", ".css", ".svg", ".txt"}:
            continue
        visible = _without_generated_brand(path.read_text(encoding="utf-8"), brand)
        if brand in visible:
            leaked.append(str(path.relative_to(ROOT)))
    assert leaked == [], "brand is hard-coded outside config.js:\n" + "\n".join(leaked)


def test_unreviewed_legal_pages_stay_marked_draft() -> None:
    flags = json.loads((PLATFORM / "flags.json").read_text(encoding="utf-8"))
    if flags.get("legalReviewed") is True:
        return
    failures: list[str] = []
    for path in sorted(DOCS.rglob("*.html")):
        parts = set(path.relative_to(DOCS).parts)
        if path.name not in LEGAL_NAMES and "legal" not in parts:
            continue
        if "DRAFT" not in path.read_text(encoding="utf-8"):
            failures.append(str(path.relative_to(ROOT)))
    assert failures == [], "legal page missing a DRAFT banner:\n" + "\n".join(failures)
