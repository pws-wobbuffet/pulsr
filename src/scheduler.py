"""
APScheduler setup for Pulsr.
"""

import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from . import fetcher

logger = logging.getLogger("pulsr.scheduler")

POLL_INTERVAL_MINUTES = 30

_scheduler: BackgroundScheduler | None = None


def start() -> None:
    global _scheduler
    _scheduler = BackgroundScheduler(
        job_defaults={"misfire_grace_time": 60, "coalesce": True},
        timezone="UTC",
    )
    _scheduler.add_job(
        fetcher.fetch_all_feeds,
        trigger=IntervalTrigger(minutes=POLL_INTERVAL_MINUTES),
        id="fetch_all",
        name="Fetch all feeds",
        replace_existing=True,
    )
    _scheduler.start()
    logger.info("Scheduler started — polling every %d minutes.", POLL_INTERVAL_MINUTES)


def stop() -> None:
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped.")
