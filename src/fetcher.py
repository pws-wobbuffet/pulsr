"""
Feed fetching and parsing via feedparser.
"""

import logging
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import feedparser

from . import database as db

logger = logging.getLogger("pulsr.fetcher")

# feedparser may emit ResourceWarnings; silence them in production.
import warnings
warnings.filterwarnings("ignore", category=ResourceWarning)


def fetch_feed(feed_id: int) -> None:
    """Fetch and upsert articles for one feed. Updates feed metadata."""
    feed_row = db.get_feed(feed_id)
    if not feed_row:
        return

    url = feed_row["url"]
    logger.info("Fetching feed %d: %s", feed_id, url)

    try:
        parsed = feedparser.parse(url)

        if parsed.get("bozo") and not parsed.entries:
            raise ValueError(f"Feed parse error: {parsed.get('bozo_exception')}")

        title = (
            parsed.feed.get("title")
            or parsed.feed.get("subtitle")
            or url
        )
        site_url = parsed.feed.get("link") or url

        db.update_feed_meta(feed_id, title, site_url, error=None)

        new_count = 0
        for entry in parsed.entries:
            guid = entry.get("id") or entry.get("link") or entry.get("title") or ""
            if not guid:
                continue

            article_title = entry.get("title", "(no title)")
            link = entry.get("link", "")
            summary = _clean_summary(entry)
            published_at = _parse_date(entry)

            db.upsert_article(feed_id, guid, article_title, link, summary, published_at)
            new_count += 1

        logger.info("Feed %d (%s): upserted %d entries", feed_id, title, new_count)

    except Exception as exc:
        logger.error("Failed to fetch feed %d (%s): %s", feed_id, url, exc)
        db.update_feed_meta(
            feed_id,
            title=feed_row.get("title") or url,
            site_url=feed_row.get("site_url") or url,
            error=str(exc),
        )


def fetch_all_feeds() -> None:
    """Fetch all feeds. Called by the scheduler."""
    feeds = db.get_feeds()
    logger.info("Scheduled refresh: fetching %d feeds", len(feeds))
    for feed in feeds:
        fetch_feed(feed["id"])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _clean_summary(entry) -> str:
    """Extract a plain-text-ish summary from a feed entry."""
    # Prefer summary_detail, then content, then summary.
    detail = entry.get("summary_detail") or {}
    text = detail.get("value") or entry.get("summary", "")
    if not text and entry.get("content"):
        text = entry["content"][0].get("value", "")
    # Truncate very long summaries.
    return text[:4000] if text else ""


def _parse_date(entry) -> str | None:
    """Parse entry date into ISO-8601 string, or return None."""
    for field in ("published", "updated"):
        raw = entry.get(f"{field}_parsed")
        if raw:
            try:
                dt = datetime(*raw[:6], tzinfo=timezone.utc)
                return dt.isoformat()
            except Exception:
                pass

    # Fallback: try string parsing.
    for field in ("published", "updated"):
        raw = entry.get(field)
        if raw:
            try:
                return parsedate_to_datetime(raw).isoformat()
            except Exception:
                pass

    return None
