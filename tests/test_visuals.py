"""Editorial charts read published vote totals and stay on the pages that load them."""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_vote_summaries_parse_only_published_totals() -> None:
    subprocess.run(["node", "tests/js/visuals.test.js"], cwd=ROOT, check=True)


def test_chart_script_is_loaded_where_the_feeds_are() -> None:
    pages = {
        "docs/index.html": "js/visuals.js",
        "docs/federal.html": "js/visuals.js",
        "docs/status.html": "js/visuals.js",
        "docs/money/rates.html": "../js/visuals.js",
    }
    for page, script in pages.items():
        text = (ROOT / page).read_text(encoding="utf-8")
        assert script in text


def test_home_lists_feed_cards_and_a_latest_actions_slot() -> None:
    text = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    assert 'class="home-briefing"' in text
    assert 'id="chart"' in text
    assert 'id="priority-list"' in text
    assert 'href="money/index.html"' in text
    assert 'href="r/index.html"' in text
    assert "js/home.js" in text
