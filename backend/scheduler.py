"""
APScheduler: runs all scrapers every 4 hours.
Also exposes run_all_scrapers() for on-demand refresh.
"""
import logging
from datetime import date

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from .database import upsert_films, log_scrape
from .scrapers import ALL_SCRAPERS

logger = logging.getLogger(__name__)

_scheduler: BackgroundScheduler | None = None


def run_all_scrapers() -> dict:
    """Scrape all venues for today. Returns per-venue status dict."""
    today = date.today().isoformat()
    results = {}

    for ScraperClass in ALL_SCRAPERS:
        scraper = ScraperClass()
        slug = scraper.slug
        logger.info("Scraping %s …", scraper.name)
        try:
            films = scraper.scrape_today()
            count = upsert_films(slug, films, today)
            status = "ok" if films else "empty"
            log_scrape(slug, status, film_count=len(films))
            results[slug] = {"status": status, "film_count": len(films)}
            logger.info("  %s → %d films (%d showtime rows)", slug, len(films), count)
        except Exception as exc:
            log_scrape(slug, "error", error_msg=str(exc))
            results[slug] = {"status": "error", "error": str(exc)}
            logger.error("  %s failed: %s", slug, exc)

    return results


def start_scheduler():
    global _scheduler
    _scheduler = BackgroundScheduler(timezone="America/New_York")
    _scheduler.add_job(
        run_all_scrapers,
        trigger=IntervalTrigger(hours=4),
        id="scrape_all",
        replace_existing=True,
        max_instances=1,
    )
    _scheduler.start()
    logger.info("Scheduler started — scraping every 4 hours")
    return _scheduler


def stop_scheduler():
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
