"""Background task loop for the NLP pillar: poll RSS feeds every N minutes,
run LLM extraction on new articles, publish risk-relevant ones onto the
unified event bus.
"""

from __future__ import annotations

import asyncio
import logging

from anthropic import Anthropic

from app.config import get_settings
from app.core.event_bus import event_bus
from app.core.pillar_status import pillar_status_tracker
from app.pillars.nlp.extractor import extract_risk_signal
from app.pillars.nlp.ingest import fetch_new_articles

logger = logging.getLogger("signalone.nlp.runner")


async def run_nlp_pillar_forever() -> None:
    settings = get_settings()
    seen_links: set[str] = set()

    if not settings.anthropic_api_key:
        pillar_status_tracker.set("nlp", "offline", "news monitoring not configured (ANTHROPIC_API_KEY not set)")
        logger.warning("ANTHROPIC_API_KEY not set - NLP pillar disabled")
        return

    client = Anthropic(api_key=settings.anthropic_api_key)
    pillar_status_tracker.set("nlp", "online", "waiting for next check")

    # First pass: mark everything currently in the feeds as "seen" without
    # extracting, so we don't immediately re-emit years of RSS backlog as
    # brand-new live events on startup (the seed script already covers history).
    fetch_new_articles(seen_links)
    logger.info("nlp pillar primed with %s existing article links", len(seen_links))

    while True:
        try:
            pillar_status_tracker.set("nlp", "processing", "checking global news sources")
            articles = await asyncio.to_thread(fetch_new_articles, seen_links)
            logger.info("nlp pillar found %s new article(s)", len(articles))

            for article in articles:
                try:
                    result = await asyncio.to_thread(extract_risk_signal, article, client)
                except Exception:
                    logger.exception("extraction failed for article %s", article.link)
                    continue
                if result.is_risk_relevant and result.event:
                    await event_bus.publish(result.event)
                    logger.info("published NLP risk event: %s", result.event.title)

            pillar_status_tracker.set(
                "nlp", "online", f"last check: reviewed {len(articles)} new article(s)"
            )
        except Exception:
            logger.exception("nlp pillar loop iteration failed")
            pillar_status_tracker.set("nlp", "online", "last check failed, retrying")

        await asyncio.sleep(settings.nlp_poll_interval_seconds)
