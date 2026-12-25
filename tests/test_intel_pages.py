import json
import re
from pathlib import Path

from intel_import.pages import PAGES, page_html

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
BANNED = (
    "coming soon",
    "planned",
    "beta",
    "launching",
    "sign up",
    "signup",
    "subscribe",
    "mean brier",
    "hit rate",
    "track record",
    "govwatcher",
    "arbitration",
    "create account",
)

PUBLIC_JSON = (
    "ledger.json",
    "brief_index.json",
    "briefs.json",
    "digests.json",
    "methodology.json",
    "bill_watch.json",
    "trade_watch.json",
    "eo_tracker.json",
    "topics.json",
    "world_context.json",
    "monthly_reports.json",
)


def test_flag_ships_off() -> None:
    flags = (DOCS / "js" / "flags.js").read_text(encoding="utf-8")
    assert '"intelProducts": false' in flags
    flag_path = ROOT / "platform" / "flags" / "production.json"
    server = json.loads(flag_path.read_text(encoding="utf-8"))
    assert server["intelProducts"] is False


def test_pages_hide_product_ui_and_make_no_accuracy_claim() -> None:
    intel = (DOCS / "js" / "intel.js").read_text(encoding="utf-8").lower()
    assert "intelproducts !== true" in intel
    for phrase in BANNED:
        assert phrase not in intel
    for path, title, page in PAGES:
        file_path = ROOT / path
        html = file_path.read_text(encoding="utf-8")
        stripped = re.sub(
            r"\n?  <!-- seo:start -->.*?<!-- seo:end -->",
            "",
            html,
            flags=re.DOTALL,
        )
        expected = page_html(title, page)
        stripped_title = re.sub(r"<title>.*?</title>", "", stripped, flags=re.DOTALL)
        expected_title = re.sub(r"<title>.*?</title>", "", expected, flags=re.DOTALL)
        assert stripped_title == expected_title
        html = re.sub(r"<title>.*?</title>", "", stripped, flags=re.DOTALL)
        assert 'id="intel-main"' in html
        assert " hidden " in html
        assert f'data-intel-page="{page}"' in html
        lowered = html.lower()
        for phrase in BANNED:
            assert phrase not in lowered
        assert "trades.html" not in html
    for name in PUBLIC_JSON:
        payload = json.loads((DOCS / "data" / "intel" / name).read_text(encoding="utf-8"))
        assert payload["published"] is False
    assert not (DOCS / "data" / "intel" / "calibration.json").exists()
    assert not (DOCS / "data" / "intel" / "accuracy.json").exists()
    assert not (DOCS / "forecasts" / "calibration.html").exists()
    assert not (DOCS / "forecasts" / "accuracy.html").exists()
