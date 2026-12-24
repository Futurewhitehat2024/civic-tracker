"""Static shells for Intel pages. The product markup is filled only when the flag is on."""

from __future__ import annotations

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
      <a href="../index.html">Home</a>
      <a href="../federal.html">Federal</a>
      <a href="../money/index.html">Money</a>
      <a href="../place/index.html">Place</a>
      <a href="../status.html">Status</a>
      <a href="../about.html">About</a>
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
    return f"""<!DOCTYPE html>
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


def write_pages(root) -> None:
    for path, title, page in PAGES:
        destination = root / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(page_html(title, page), encoding="utf-8")
