"""RSS/news ingestion for the NLP pillar. Pulls articles from the feeds in
`data/rss_sources.yaml` and hands new (never-seen) articles to the extractor.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import feedparser
import yaml

from app.config import get_settings

logger = logging.getLogger("signalone.nlp.ingest")


@dataclass(frozen=True)
class Article:
    source_name: str
    source_url: str
    title: str
    link: str
    summary: str


def load_rss_sources() -> list[dict]:
    settings = get_settings()
    path = settings.rss_sources_path
    if not path.exists():
        logger.warning("rss_sources.yaml not found at %s", path)
        return []
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return data.get("sources", [])


def fetch_new_articles(seen_links: set[str], max_per_feed: int = 8) -> list[Article]:
    """Fetches the latest entries from each configured feed, skipping any
    link already present in `seen_links` (mutated in place with new links
    from this pass so callers can persist/reuse it across polls).
    """
    articles: list[Article] = []
    for source in load_rss_sources():
        name, url = source.get("name", "unknown"), source.get("url")
        if not url:
            continue
        try:
            parsed = feedparser.parse(url)
        except Exception:
            logger.exception("failed to parse feed %s (%s)", name, url)
            continue

        if parsed.bozo and not parsed.entries:
            logger.warning("feed %s (%s) returned no usable entries", name, url)
            continue

        for entry in parsed.entries[:max_per_feed]:
            link = entry.get("link", "")
            if not link or link in seen_links:
                continue
            seen_links.add(link)
            articles.append(
                Article(
                    source_name=name,
                    source_url=url,
                    title=entry.get("title", "").strip(),
                    link=link,
                    summary=entry.get("summary", entry.get("title", "")).strip(),
                )
            )
    return articles
