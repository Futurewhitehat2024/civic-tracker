"""Derived files written after a scrape.

Each step reads the feeds that were just published. None of them invents a
date the official record did not carry.
"""

from scrapers.deadlines import write_deadlines
from scrapers.feeds import write_kind_feeds
from scrapers.shards import write_shards


def finalize_platform(ctx) -> None:
    write_shards(ctx)
    write_deadlines(ctx)
    write_kind_feeds(ctx)
