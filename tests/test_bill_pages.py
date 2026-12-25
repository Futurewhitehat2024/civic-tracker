"""The bill pages publish the validated records and avoid teaser copy."""

import json
import re
from pathlib import Path

from content.civic.publish import build_bill_feed

ROOT = Path(__file__).resolve().parents[1]
FEED = ROOT / "docs" / "bills" / "bills.json"
TEASERS = (
    "coming soon",
    "beta soon",
    "launching soon",
    "planned feature",
    "sign up",
    "subscribe",
    "govwatcher",
    "civic tracker",
)


def test_published_feed_matches_validated_records():
    assert json.loads(FEED.read_text(encoding="utf-8")) == build_bill_feed(
        ROOT / "content" / "civic" / "bills"
    )


def test_bill_pages_use_the_site_name_and_avoid_teaser_copy():
    home = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    assert 'href="bills/index.html"' in home
    pages = [
        ROOT / "docs" / "bills" / "index.html",
        ROOT / "docs" / "bills" / "bill.html",
        ROOT / "docs" / "bills" / "bills.js",
    ]
    for path in pages:
        text = path.read_text(encoding="utf-8").lower()
        text = re.sub(r"<!-- seo:start -->.*?<!-- seo:end -->", "", text, flags=re.DOTALL)
        text = re.sub(r"<title>.*?</title>", "", text, flags=re.DOTALL)
        for phrase in TEASERS:
            assert phrase not in text, path.name
    listing = (ROOT / "docs" / "bills" / "index.html").read_text(encoding="utf-8")
    assert 'for="bill-search"' in listing
    assert "data-site-name" in listing
    script = (ROOT / "docs" / "bills" / "bills.js").read_text(encoding="utf-8")
    assert "innerHTML" not in script
    assert "Civic.name" in script
    assert "trades" not in script.lower()
