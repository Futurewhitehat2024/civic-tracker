"""Write docs/r/{kind}/{id}.html from the public federal feeds."""

from pathlib import Path

from scripts.site_build.bootstrap import build_bootstrap_from_repo
from scripts.site_build.chrome import stamp_from_repo
from scripts.site_build.counties import build_counties_from_repo
from scripts.site_build.feeds import build_feeds_from_repo
from scripts.site_build.guard import guard_record_pages
from scripts.site_build.prerender import prerender_from_repo
from scripts.site_build.pwa import build_pwa_from_repo
from scripts.site_build.records import build_from_repo
from scripts.site_build.search_index import build_search_from_repo
from scripts.site_build.stories import build_stories_from_repo
from scripts.site_build.titles import stamp_titles
from scripts.site_build.wave11 import build_wave11_from_repo
from scripts.site_build.widgets import build_widgets_from_repo
from scripts.sync_seo import sync as sync_seo


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    count = build_from_repo(root)
    guard_record_pages(root / "docs" / "r")
    indexed = build_search_from_repo(root)
    build_widgets_from_repo(root)
    build_feeds_from_repo(root)
    build_stories_from_repo(root)
    build_pwa_from_repo(root)
    build_wave11_from_repo(root)
    build_bootstrap_from_repo(root)
    prerender_from_repo(root)
    stamped = stamp_from_repo(root)
    counties = build_counties_from_repo(root)
    stamp_titles(root / "docs")
    sync_seo()
    print(
        f"Wrote {count} record pages and indexed {indexed} records; "
        f"stamped {stamped} pages and {counties} county pages"
    )


if __name__ == "__main__":
    main()
