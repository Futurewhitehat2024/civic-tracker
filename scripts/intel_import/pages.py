"""Static shells for Intel pages. The product markup is filled only when the flag is on."""

from __future__ import annotations

from scripts.site_build.chrome import stamp_html

PAGES = (
    ("docs/briefs/index.html", "Briefs", "brief-archive"),
    ("docs/briefs/brief.html", "Brief", "brief"),
    ("docs/briefs/digest.html", "What changed", "digest"),
    ("docs/briefs/context.html", "Context", "context"),
    ("docs/forecasts/index.html", "Forecast ledger", "ledger"),
    ("docs/forecasts/methodology.html", "How a forecast is scored", "methodology"),
    ("docs/forecasts/bill.html", "Named bills", "bills"),
    ("docs/watch/trade.html", "Trade orders", "trade"),
    ("docs/watch/topics.html", "Topics", "topics"),
    ("docs/eo/index.html", "Executive orders", "orders"),
    ("docs/reports/index.html", "Monthly reports", "reports"),
)

_NAV = """
      <a href="../index.html">Briefing</a>
      <a href="../money/awards.html">Contracts &amp; Awards</a>
      <a href="../federal.html">Rulemaking</a>
      <a href="../bills/index.html">Legislation</a>
      <a href="../place/index.html">Florida Counties</a>
      <a href="../coverage.html">Coverage</a>
      <a href="../search.html">Search</a>
"""


def page_html(title: str, page: str) -> str:
    main = (
        '<main id="intel-main" class="wrap intel-wrap" hidden '
        f'data-intel-page="{page}" data-intel-root="../data/intel"></main>'
    )
    footer = (
        "Official public records only. Not affiliated with the U.S. government. "
        "Not legal or financial advice."
    )
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title}</title>
  <link rel="stylesheet" href="../css/site.css">
  <link rel="stylesheet" href="../css/intel.css">
  <link rel="icon" href="../favicon.svg" type="image/svg+xml">
  <link rel="icon" href="../favicon.ico" sizes="32x32">
  <script src="../js/theme.js"></script>
</head>
<body data-page-title="{title}">
  <a class="skip" href="#intel-main">Skip to content</a>
  <header class="site-header wrap">
    <a class="site-name" href="../index.html" data-site-name></a>
    <nav aria-label="Primary">{_NAV}    </nav>
  </header>
  {main}
  <footer class="site-footer wrap">
    <p>{footer}</p>
  </footer>
  <script src="../js/config.js"></script>
  <script src="../js/flags.js"></script>
  <script src="../js/common.js"></script>
  <script src="../js/chrome.js"></script>
  <script src="../js/intel.js"></script>
</body>
</html>
"""
    rel = {
        "Briefs": "briefs/index.html",
        "Brief": "briefs/brief.html",
        "What changed": "briefs/digest.html",
        "Context": "briefs/context.html",
        "Forecast ledger": "forecasts/index.html",
        "How a forecast is scored": "forecasts/methodology.html",
        "Named bills": "forecasts/bill.html",
        "Trade orders": "watch/trade.html",
        "Topics": "watch/topics.html",
        "Executive orders": "eo/index.html",
        "Monthly reports": "reports/index.html",
    }[title]
    return stamp_html(html, rel)


def write_pages(root) -> None:
    for path, title, page in PAGES:
        destination = root / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(page_html(title, page), encoding="utf-8")
