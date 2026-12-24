"""Bill and official indexes for the browser extension. No private individuals."""

import html
import json
import re
from pathlib import Path
from urllib.parse import urlparse

from scripts.site_build.policy import (
    absolute_url,
    brand_name_from_config,
    load_policy,
    safe_http_url,
    source_enabled,
)
from scripts.site_build.records import Record, _document, _og_tags, collect_records

_POLICY_PATH = Path(__file__).with_name("source_policy.json")
_BILL_KEY = re.compile(r"^(hr|hjres|sjres|hconres|sconres|hres|sres|s)(\d+)$")
_CHAMBER = {"sen": "Senate", "rep": "House"}


def bill_key(identifier: str | None) -> str | None:
    if not identifier:
        return None
    compact = re.sub(r"[^a-z0-9]", "", identifier.lower())
    match = _BILL_KEY.fullmatch(compact)
    if match is None:
        return None
    return match.group(1) + match.group(2)


def bill_index(records: list[Record], policy: dict) -> dict[str, dict]:
    chosen: dict[str, Record] = {}
    for record in records:
        if record.kind != "bill":
            continue
        key = bill_key(record.identifier)
        if key is None:
            continue
        current = chosen.get(key)
        if current is None or (record.date, record.id) > (current.date, current.id):
            chosen[key] = record
    return {
        key: {
            "href": absolute_url(policy, "r", record.kind, f"{record.id}.html"),
            "title": record.title,
        }
        for key, record in sorted(chosen.items())
    }


def officials_from_roster(roster: list, policy: dict, as_of: str) -> list[dict]:
    if not source_enabled(policy, "congress-legislators"):
        return []
    people = []
    for member in roster:
        if not isinstance(member, dict):
            continue
        official = _official(member, policy, as_of)
        if official is not None:
            people.append(official)
    return people


def extension_manifest(name: str, policy: dict) -> dict:
    host = urlparse(str(policy.get("site_origin") or "")).netloc or "localhost"
    exclude = [f"*://{host}/*", "*://futurewhitehat2024.github.io/*"]
    return {
        "manifest_version": 3,
        "name": f"{name} records",
        "version": "1.0.0",
        "description": (
            "Highlight bill numbers and official names on a page "
            "and open their public record pages."
        ),
        "content_scripts": [
            {
                "matches": ["http://*/*", "https://*/*"],
                "exclude_matches": exclude,
                "js": ["highlight.js", "content.js"],
                "css": ["highlight.css"],
                "run_at": "document_idle",
            }
        ],
        "web_accessible_resources": [
            {
                "resources": ["bills.json", "officials.json"],
                "matches": ["http://*/*", "https://*/*"],
            }
        ],
    }


def render_official_page(official: dict, policy: dict) -> str:
    party = official.get("party")
    party_text = f"Party as reported: {party}." if party else "No party label is in the roster."
    website = safe_http_url(official.get("url"))
    website_html = (
        f'<p><a href="{html.escape(website)}">Official website</a></p>' if website else ""
    )
    member_url = safe_http_url(official.get("memberUrl"))
    member_html = (
        f'<p><a href="{html.escape(member_url)}">Congress.gov member page</a></p>'
        if member_url
        else ""
    )
    body = "\n".join(
        (
            "<p class=\"meta\">"
            f"{html.escape(official.get('chamber') or '')} · "
            f"{html.escape(official.get('state') or '')} · {html.escape(party_text)}</p>",
            website_html,
            member_html,
            "<section class=\"citation\">",
            "<h2>Source and citation</h2>",
            "<p>Source: <a href=\"https://github.com/unitedstates/congress-legislators\">"
            "congress-legislators</a> current members file. "
            f"As of <time datetime=\"{html.escape(official['asOf'])}\">"
            f"{html.escape(official['asOf'])}</time>. License: CC0-1.0. "
            "This page lists a current official. It is not a profile of a private individual.</p>",
            "</section>",
            "<p class=\"note\">This page is assembled from the roster by a fixed template. "
            "It is not legal or financial advice.</p>",
        )
    )
    return _document(
        policy,
        depth=2,
        rel=f"r/official/{official['id']}.html",
        page_title=official["name"],
        heading=html.escape(official["name"]),
        description=f"{official['name']}, {official.get('chamber') or 'official'}",
        canonical=absolute_url(policy, "r", "official", f"{official['id']}.html"),
        extra_head=_og_tags(
            html.escape(official["name"]),
            f"{official['name']}, {official.get('chamber') or 'official'}",
            absolute_url(policy, "r", "official", f"{official['id']}.html"),
            absolute_url(policy, "r", "og-card.png"),
        ),
        body=body,
    )


def highlighter_officials(officials: list[dict]) -> list[dict]:
    """Unique full names only, longest first, so a shorter name cannot steal a longer one."""
    seen: dict[str, dict] = {}
    for official in officials:
        name = official["name"]
        if name in seen:
            seen[name] = None
            continue
        seen[name] = official
    unique = [official for official in seen.values() if official is not None]
    aliases: dict[str, dict | None] = {}
    for official in unique:
        short = _without_middle_initial(official["name"])
        if short == official["name"]:
            continue
        if short in aliases:
            aliases[short] = None
            continue
        aliases[short] = official
    for short, official in aliases.items():
        if official is None or short in seen:
            continue
        unique.append({"name": short, "href": official["href"]})
    unique.sort(key=lambda official: len(official["name"]), reverse=True)
    return [{"name": official["name"], "href": official["href"]} for official in unique]


def _without_middle_initial(name: str) -> str:
    parts = name.replace('"', "").split()
    kept = [part for part in parts if not re.fullmatch(r"[A-Z]\.", part)]
    return " ".join(kept)


def _official(member: dict, policy: dict, as_of: str) -> dict | None:
    bioguide = str((member.get("id") or {}).get("bioguide") or "")
    name = str((member.get("name") or {}).get("official_full") or "").strip()
    terms = member.get("terms") if isinstance(member.get("terms"), list) else []
    if not bioguide.isalnum() or len(name.split()) < 2 or not terms:
        return None
    term = terms[-1] if isinstance(terms[-1], dict) else {}
    chamber = _CHAMBER.get(str(term.get("type") or ""))
    if chamber is None:
        return None
    return {
        "id": bioguide,
        "name": name,
        "chamber": chamber,
        "state": str(term.get("state") or ""),
        "party": str(term.get("party") or "") or None,
        "url": safe_http_url(term.get("url")),
        "memberUrl": f"https://www.congress.gov/member/_/{bioguide}",
        "asOf": as_of,
        "href": absolute_url(policy, "r", "official", f"{bioguide}.html"),
    }


def build_extension_from_repo(root: Path, roster_path: Path, as_of: str) -> dict[str, int]:
    policy = load_policy(_POLICY_PATH)
    config = (root / "docs" / "js" / "config.js").read_text(encoding="utf-8")
    name = brand_name_from_config(config)
    policy["site_name"] = name
    federal = json.loads((root / "docs" / "data" / "federal.json").read_text(encoding="utf-8"))
    notices = json.loads(
        (root / "docs" / "data" / "federal-notices.json").read_text(encoding="utf-8")
    )
    records = collect_records(federal, notices, policy)
    roster = json.loads(roster_path.read_text(encoding="utf-8"))
    officials = officials_from_roster(roster, policy, as_of)
    extension = root / "extension"
    extension.mkdir(parents=True, exist_ok=True)
    (extension / "bills.json").write_text(
        json.dumps(bill_index(records, policy), ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    (extension / "officials.json").write_text(
        json.dumps(highlighter_officials(officials), ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    (extension / "manifest.json").write_text(
        json.dumps(extension_manifest(name, policy), indent=2) + "\n",
        encoding="utf-8",
    )
    out_dir = root / "docs" / "r" / "official"
    out_dir.mkdir(parents=True, exist_ok=True)
    keep = {f"{official['id']}.html" for official in officials}
    for official in officials:
        (out_dir / f"{official['id']}.html").write_text(
            render_official_page(official, policy),
            encoding="utf-8",
        )
    for path in out_dir.glob("*.html"):
        if path.name not in keep:
            path.unlink()
    return {"bills": len(bill_index(records, policy)), "officials": len(officials)}
