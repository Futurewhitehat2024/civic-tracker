"""Turn federal feed JSON into per-record HTML pages.

The builder never reads congressional trade filings.
"""

import hashlib
import json
import re
import struct
import zlib
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from scripts.site_build.policy import (
    absolute_url,
    brand_name_from_config,
    load_policy,
    safe_http_url,
    source_enabled,
    source_entry,
)

KIND_LABELS = {
    "bill": "Bill",
    "vote": "Vote",
    "executive_order": "Executive order",
    "federal_register": "Federal Register",
}
KIND_DIRS = tuple(KIND_LABELS)
CHAMBER_LABELS = {"house": "House", "senate": "Senate"}
FEDERAL_FEED = "federal actions feed"
NOTICES_FEED = "Federal Register notices feed"
_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,120}")
_POLICY_PATH = Path(__file__).with_name("source_policy.json")


@dataclass(frozen=True)
class Record:
    kind: str
    id: str
    title: str
    date: str
    url: str | None
    source: str
    summary: str | None
    identifier: str | None
    chamber: str | None
    document_type: str | None
    party_tallies: tuple[tuple[str, tuple[tuple[str, int], ...]], ...]
    as_of: str
    feed_name: str

    @property
    def key(self) -> str:
        return f"{self.kind}/{self.id}"


@dataclass(frozen=True)
class BuildResult:
    page_count: int
    pages: dict[str, str]


def safe_record_id(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    if "/" in value or "\\" in value or ".." in value:
        return None
    if _ID_RE.fullmatch(value) is None:
        return None
    return value


def content_hash(record: Record) -> str:
    payload = {
        "chamber": record.chamber,
        "date": record.date,
        "document_type": record.document_type,
        "id": record.id,
        "identifier": record.identifier,
        "kind": record.kind,
        "party_tallies": record.party_tallies,
        "source": record.source,
        "summary": record.summary,
        "title": record.title,
        "url": record.url,
    }
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def collect_records(federal: dict, notices: dict, policy: dict) -> list[Record]:
    """Federal items win when a notice repeats the same kind and id."""
    chosen: dict[tuple[str, str], Record] = {}
    for record in _records_from_feed(federal, policy, FEDERAL_FEED):
        chosen[(record.kind, record.id)] = record
    for record in _records_from_feed(notices, policy, NOTICES_FEED):
        chosen.setdefault((record.kind, record.id), record)
    return list(chosen.values())


def merge_revisions(previous: dict, records: Iterable[Record]) -> dict:
    """Append a revision when the recorded fields change. Keep absent records."""
    merged = {
        key: [dict(entry) for entry in history]
        for key, history in previous.items()
        if isinstance(history, list)
    }
    for record in records:
        history = list(merged.get(record.key, []))
        digest = content_hash(record)
        if not history or history[-1].get("hash") != digest:
            history.append(
                {
                    "at": record.as_of,
                    "hash": digest,
                    "title": record.title,
                    "date": record.date,
                }
            )
        merged[record.key] = history
    return merged


def build_record_site(
    *,
    records: list[Record],
    revisions: dict,
    policy: dict,
    out_dir: Path,
    write: bool = True,
) -> BuildResult:
    publishable = [record for record in records if source_enabled(policy, record.source)]
    pages = {
        f"{record.kind}/{record.id}.html": render_record_page(record, revisions, policy)
        for record in publishable
    }
    pages["index.html"] = render_index_page(publishable, policy)
    if write:
        _write_outputs(out_dir, pages, publishable, revisions, policy)
    return BuildResult(page_count=len(publishable), pages=pages)


def build_from_repo(root: Path) -> int:
    policy = load_policy(_POLICY_PATH)
    config = (root / "docs" / "js" / "config.js").read_text(encoding="utf-8")
    policy["site_name"] = brand_name_from_config(config)
    federal = _read_feed(root / "docs" / "data" / "federal.json")
    notices = _read_feed(root / "docs" / "data" / "federal-notices.json")
    out_dir = root / "docs" / "r"
    previous = _read_json(out_dir / "revisions.json")
    records = collect_records(federal, notices, policy)
    revisions = merge_revisions(previous, records)
    result = build_record_site(
        records=records,
        revisions=revisions,
        policy=policy,
        out_dir=out_dir,
    )
    return result.page_count


def render_record_page(record: Record, revisions: dict, policy: dict) -> str:
    canonical = absolute_url(policy, "r", record.kind, f"{record.id}.html")
    entry = source_entry(policy, record.source)
    homepage = safe_http_url(entry.get("homepage"))
    license_name = entry.get("license") if isinstance(entry.get("license"), str) else None
    history = revisions.get(record.key) if isinstance(revisions.get(record.key), list) else []
    description = _clip(record.summary or _fallback_description(record))
    meta = " · ".join(_meta_parts(record))
    official = ""
    if record.url:
        official = f' <a href="{_esc(record.url)}">Official document</a>.'
    source_html = _esc(record.source)
    if homepage:
        source_html = f'<a href="{_esc(homepage)}">{source_html}</a>'
    license_html = f" License: {_esc(license_name)}." if license_name else ""
    revision_items = "\n".join(_revision_item(item) for item in history if isinstance(item, dict))
    if not revision_items:
        revision_items = "<li>No earlier revision is stored for this snapshot.</li>"
    image = absolute_url(policy, "r", "og-card.png")
    title = _esc(record.title)
    as_of = _esc(record.as_of)
    citation = (
        f"<p>Source: {source_html}. As of "
        f'<time datetime="{as_of}">{as_of}</time>.'
        f"{official}{license_html} "
        f"Recorded from the {_esc(record.feed_name)}.</p>"
    )
    revision_note = (
        "A revision is added when the title, date, summary, "
        "identifier, or official link in the feed changes."
    )
    template_note = (
        "Text on this page is filled from source fields by a fixed template. "
        "The official document is the record. "
        "If a field looks wrong, the linked document governs."
    )
    body = "\n".join(
        (
            f'<p class="meta">{_esc(meta)}</p>',
            '<section class="card citation">',
            "<h2>Source and citation</h2>",
            citation,
            "</section>",
            _summary_block(record.summary),
            _party_block(record),
            '<section class="card">',
            "<h2>Revisions</h2>",
            '<ol class="revisions">',
            revision_items,
            "</ol>",
            f'<p class="note">{revision_note}</p>',
            "</section>",
            f'<p>Share this record: <a href="{_esc(canonical)}">Permanent link</a></p>',
            f'<p class="note">{template_note}</p>',
        )
    )
    return _document(
        policy,
        depth=2,
        page_title=record.title,
        heading=title,
        description=description,
        canonical=canonical,
        extra_head=_og_tags(title, description, canonical, image),
        body=body,
    )


def render_index_page(records: list[Record], policy: dict) -> str:
    canonical = absolute_url(policy, "r", "index.html")
    if not records:
        body = "<p>No records in this snapshot.</p>"
        description = (
            "Per-record pages for federal bills, votes, and Federal Register documents."
        )
        return _document(
            policy,
            depth=1,
            page_title="Records",
            heading="Records",
            description=description,
            canonical=canonical,
            extra_head=_og_tags(
                "Records",
                description,
                canonical,
                absolute_url(policy, "r", "og-card.png"),
            ),
            body=body,
        )
    as_of = max(record.as_of for record in records)
    counts = {kind: 0 for kind in KIND_DIRS}
    for record in records:
        counts[record.kind] = counts.get(record.kind, 0) + 1
    nouns = {
        "bill": ("bill", "bills"),
        "vote": ("vote", "votes"),
        "executive_order": ("executive order", "executive orders"),
        "federal_register": ("Federal Register document", "Federal Register documents"),
    }
    count_text = ", ".join(
        f"{counts[kind]:,} {nouns[kind][0 if counts[kind] == 1 else 1]}"
        for kind in KIND_DIRS
        if counts[kind]
    )
    newest = sorted(records, key=lambda record: (record.date, record.id), reverse=True)[:20]
    items = "\n".join(_index_item(record) for record in newest)
    stamped = _esc(as_of)
    lead = (
        "One page for each bill, vote, executive order, and Federal Register document "
        "in the public feed. Each page names the source, the time it was recorded, "
        "and the official document."
    )
    list_note = (
        "Without JavaScript, the newest 20 are listed. "
        "With JavaScript, the type menu lists every record of that type."
    )
    body = "\n".join(
        (
            f'<p class="lead">{lead}</p>',
            (
                f'<p class="note">As of <time datetime="{stamped}">'
                f"{stamped}</time>. {_esc(count_text)}.</p>"
            ),
            '<form id="record-filters" class="filters">',
            "<label>Type",
            '<select id="record-kind" name="kind">',
            '<option value="">All types</option>',
            '<option value="bill">Bills</option>',
            '<option value="vote">Votes</option>',
            '<option value="executive_order">Executive orders</option>',
            '<option value="federal_register">Federal Register</option>',
            "</select>",
            "</label>",
            "</form>",
            '<div id="record-list">',
            "<h2>Newest records</h2>",
            '<ul class="link-list">',
            items,
            "</ul>",
            "</div>",
            f'<p id="record-note" class="note">{list_note}</p>',
        )
    )
    return _document(
        policy,
        depth=1,
        page_title="Records",
        heading="Records",
        description=(
            "Per-record pages for federal bills, votes, and Federal Register documents."
        ),
        canonical=canonical,
        extra_head=_og_tags(
            "Records",
            "Per-record pages for federal bills, votes, and Federal Register documents.",
            canonical,
            absolute_url(policy, "r", "og-card.png"),
        ),
        body=body,
        scripts=("catalog.js",),
    )


def _records_from_feed(feed: dict, policy: dict, feed_name: str) -> list[Record]:
    as_of = feed.get("updated") if isinstance(feed.get("updated"), str) else ""
    items = feed.get("items") if isinstance(feed.get("items"), list) else []
    records = []
    for item in items:
        record = _record_from_item(item, policy, as_of, feed_name)
        if record is not None:
            records.append(record)
    return records


def _record_from_item(item: object, policy: dict, as_of: str, feed_name: str) -> Record | None:
    if not isinstance(item, dict):
        return None
    kind = item.get("kind")
    record_id = safe_record_id(item.get("id"))
    title = item.get("title") if isinstance(item.get("title"), str) else ""
    date = item.get("date") if isinstance(item.get("date"), str) else ""
    source = item.get("source") if isinstance(item.get("source"), str) else ""
    if kind not in KIND_LABELS or record_id is None or not title or not date or not source:
        return None
    if not source_enabled(policy, source):
        return None
    return Record(
        kind=kind,
        id=record_id,
        title=title,
        date=date,
        url=safe_http_url(item.get("url")),
        source=source,
        summary=_optional_text(item.get("summary")),
        identifier=_optional_text(item.get("identifier")),
        chamber=_optional_text(item.get("chamber")),
        document_type=_optional_text(item.get("documentType")),
        party_tallies=_party_tallies(item.get("partyTallies")),
        as_of=as_of,
        feed_name=feed_name,
    )


def _party_tallies(value: object) -> tuple[tuple[str, tuple[tuple[str, int], ...]], ...]:
    """Keep official party counts only. Member names are not stored."""
    if not isinstance(value, dict):
        return ()
    parties = []
    for party, counts in value.items():
        if not isinstance(party, str) or not isinstance(counts, dict):
            continue
        row = []
        for key in ("yea", "nay", "present", "notVoting"):
            count = counts.get(key)
            if isinstance(count, int) and not isinstance(count, bool) and count >= 0:
                row.append((key, count))
        if row:
            parties.append((party, tuple(row)))
    return tuple(parties)


def _party_block(record: Record) -> str:
    if not record.party_tallies:
        return ""
    rows = []
    for party, counts in record.party_tallies:
        bits = ", ".join(f"{label} {count}" for label, count in counts)
        rows.append(f"<li>{_esc(party)}: {_esc(bits)}</li>")
    return (
        "<section class=\"card\"><h2>Party breakdown</h2><ul class=\"link-list\">"
        + "".join(rows)
        + "</ul></section>"
    )


def _optional_text(value: object) -> str | None:
    if isinstance(value, str) and value.strip():
        return value
    return None


def _write_outputs(
    out_dir: Path,
    pages: dict[str, str],
    records: list[Record],
    revisions: dict,
    policy: dict,
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    written: set[str] = set()
    for relative, html in pages.items():
        path = out_dir / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(html, encoding="utf-8")
        written.add(relative)
    _delete_stale_pages(out_dir, written)
    catalog = {
        "asOf": max((record.as_of for record in records), default=None),
        "items": [_catalog_item(record) for record in _sorted_records(records)],
    }
    (out_dir / "catalog.json").write_text(
        json.dumps(catalog, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    (out_dir / "revisions.json").write_text(
        json.dumps(revisions, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    image = out_dir / "og-card.png"
    if not image.exists():
        image.write_bytes(_solid_png(1200, 630, (29, 74, 60, 255)))


def _delete_stale_pages(out_dir: Path, written: set[str]) -> None:
    for kind in KIND_DIRS:
        folder = out_dir / kind
        if not folder.is_dir():
            continue
        for path in folder.glob("*.html"):
            relative = f"{kind}/{path.name}"
            if relative not in written:
                path.unlink()


def _catalog_item(record: Record) -> dict:
    return {
        "kind": record.kind,
        "id": record.id,
        "title": record.title,
        "date": record.date,
        "identifier": record.identifier,
        "source": record.source,
        "href": f"{record.kind}/{record.id}.html",
    }


def _sorted_records(records: list[Record]) -> list[Record]:
    return sorted(records, key=lambda record: (record.date, record.id), reverse=True)


def _index_item(record: Record) -> str:
    bits = [record.identifier, record.date, record.source]
    detail = " — ".join(bit for bit in bits if bit)
    href = f"{record.kind}/{record.id}.html"
    return f'<li><a href="{_esc(href)}">{_esc(record.title)}</a> — {_esc(detail)}</li>'


def _revision_item(entry: dict) -> str:
    when = entry.get("at") if isinstance(entry.get("at"), str) else ""
    title = entry.get("title") if isinstance(entry.get("title"), str) else ""
    date = entry.get("date") if isinstance(entry.get("date"), str) else ""
    digest = entry.get("hash") if isinstance(entry.get("hash"), str) else ""
    return (
        f"<li><time datetime=\"{_esc(when)}\">{_esc(when)}</time> — {_esc(title)}"
        f" ({_esc(date)}, revision {_esc(digest)})</li>"
    )


def _summary_block(summary: str | None) -> str:
    if not summary:
        return ""
    return (
        f'<section class="card"><h2>Summary from the source</h2>'
        f"<p>{_esc(summary)}</p></section>"
    )


def _meta_parts(record: Record) -> list[str]:
    chamber = CHAMBER_LABELS.get(record.chamber or "", record.chamber)
    parts = [
        KIND_LABELS.get(record.kind, record.kind),
        record.document_type,
        record.identifier,
        record.date,
        chamber,
        record.source,
    ]
    return [part for part in parts if part]


def _clip(text: str, limit: int = 240) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def _fallback_description(record: Record) -> str:
    label = KIND_LABELS.get(record.kind, "Record")
    identifier = f" {record.identifier}" if record.identifier else ""
    return f"{label}{identifier} from {record.source}, dated {record.date}."


def _og_tags(title: str, description: str, canonical: str, image: str) -> str:
    safe_description = _esc(description)
    return f"""<meta property="og:title" content="{title}">
  <meta property="og:description" content="{safe_description}">
  <meta property="og:url" content="{_esc(canonical)}">
  <meta property="og:type" content="article">
  <meta property="og:image" content="{_esc(image)}">
  <meta name="twitter:card" content="summary">"""


def _document(
    policy: dict,
    *,
    depth: int,
    page_title: str,
    heading: str,
    description: str,
    canonical: str,
    extra_head: str,
    body: str,
    scripts: tuple[str, ...] = (),
) -> str:
    prefix = "../" * depth
    script_srcs = (
        f"{prefix}js/config.js",
        f"{prefix}js/common.js",
        f"{prefix}js/chrome.js",
        f"{prefix}js/pwa.js",
        *scripts,
    )
    script_tags = "\n  ".join(f'<script src="{_esc(src)}"></script>' for src in script_srcs)
    head_extra = f"\n  {extra_head}" if extra_head else ""
    nav = _nav(prefix, depth)
    script_block = f"\n  {script_tags}" if script_tags else ""
    return f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{_esc(page_title)}</title>
  <meta name="description" content="{_esc(description)}">
  <link rel="canonical" href="{_esc(canonical)}">
  <link rel="stylesheet" href="{prefix}css/site.css">
  <link rel="stylesheet" href="{prefix}r/record.css">
  <link rel="icon" href="{prefix}favicon.svg" type="image/svg+xml">
  <link rel="icon" href="{prefix}favicon.ico" sizes="32x32">
  <link rel="manifest" href="{prefix}manifest.webmanifest">{head_extra}
  <script src="{prefix}js/theme.js"></script>
</head>
<body data-page-title="{_esc(page_title)}">
  <a class="skip-link" href="#content">Skip to main content</a>
  <header class="site-header wrap">
    <a class="site-name" href="{prefix}index.html" data-site-name></a>
    {nav}
  </header>
  <main id="content" class="wrap">
    <h1>{heading}</h1>
    {body}
  </main>
  <footer class="site-footer wrap">
    <p data-disclosure="d5"><span data-site-name></span> is a private service. It is not affiliated with, operated by or endorsed by any government agency.</p>
    <p data-disclosure="d4"><span data-site-name></span> is nonpartisan and independent. It does not endorse or oppose any candidate, party, measure, or official.</p>
    <p data-disclosure="d1">Information only. Not legal, financial, tax, insurance or investment advice. Data may be delayed or wrong; verify at the official source.</p>
    <nav aria-label="Legal" data-legal-nav>
      <a href="{prefix}legal/terms.html">Terms</a>
      <a href="{prefix}legal/privacy.html">Privacy</a>
      <a href="{prefix}legal/acceptable-use.html">Acceptable use</a>
      <a href="{prefix}legal/disclaimer.html">Disclaimer</a>
      <a href="{prefix}legal/dmca.html">DMCA</a>
      <a href="{prefix}legal/fcra.html">FCRA</a>
      <a href="{prefix}legal/accessibility.html">Accessibility</a>
      <a href="{prefix}legal/contact.html">Contact</a>
      <a href="{prefix}corrections.html">Corrections</a>
      <a href="{prefix}methodology.html">Our data</a>
    </nav>
    <p><a data-repository href="https://github.com/Futurewhitehat2024/civic-tracker">Source code</a></p>
  </footer>{script_block}
</body>
</html>
"""


def _nav(prefix: str, depth: int) -> str:
    records_href = "index.html" if depth == 1 else "../index.html"
    links = (
        ("Home", f"{prefix}index.html", False),
        ("Federal", f"{prefix}federal.html", False),
        ("Money", f"{prefix}money/index.html", False),
        ("Bills", f"{prefix}bills/index.html", False),
        ("Place", f"{prefix}place/index.html", False),
        ("Records", records_href, depth == 1),
        ("Search", f"{prefix}search/index.html", False),
        ("Status", f"{prefix}status.html", False),
        ("About", f"{prefix}about.html", False),
    )
    anchors = []
    for label, href, current in links:
        current_attr = ' aria-current="page"' if current else ""
        anchors.append(f'<a href="{href}"{current_attr}>{label}</a>')
    return '<nav aria-label="Primary">\n      ' + "\n      ".join(anchors) + "\n    </nav>"


def _esc(value: object) -> str:
    text = "" if value is None else str(value)
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _read_feed(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} is not a feed object")
    return data


def _read_json(path: Path) -> dict:
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        return data
    return {}


def _solid_png(width: int, height: int, rgba: tuple[int, int, int, int]) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        length = struct.pack(">I", len(data))
        crc = struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return length + tag + data + crc

    row = b"\x00" + bytes(rgba) * width
    compressed = zlib.compress(row * height, 9)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    parts = (
        b"\x89PNG\r\n\x1a\n",
        chunk(b"IHDR", ihdr),
        chunk(b"IDAT", compressed),
        chunk(b"IEND", b""),
    )
    return b"".join(parts)
