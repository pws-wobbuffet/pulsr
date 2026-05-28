"""
Pulsr — FastAPI application.
"""

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, HttpUrl

from . import database as db
from . import fetcher, scheduler

logger = logging.getLogger("pulsr")
logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
ARTICLE_LIMIT_MAX = int(os.getenv("ARTICLE_LIMIT_MAX", "100"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    if db.feed_exists_empty():
        logger.info("Empty database — seeding default feeds.")
        for url in db.DEFAULT_FEEDS:
            feed_id = db.add_feed(url)
            fetcher.fetch_feed(feed_id)

    scheduler.start()
    yield
    scheduler.stop()


app = FastAPI(title="Pulsr", version="0.1.0", lifespan=lifespan)


# ---------------------------------------------------------------------------
# Pydantic models
# ---------------------------------------------------------------------------

class AddFeedRequest(BaseModel):
    url: HttpUrl


# ---------------------------------------------------------------------------
# Feed routes
# ---------------------------------------------------------------------------

@app.get("/api/feeds")
def list_feeds():
    return db.get_feeds()


@app.post("/api/feeds", status_code=201)
def add_feed(body: AddFeedRequest):
    feed_id = db.add_feed(str(body.url))
    fetcher.fetch_feed(feed_id)
    return db.get_feed(feed_id)


@app.delete("/api/feeds/{feed_id}", status_code=204)
def delete_feed(feed_id: int):
    if not db.delete_feed(feed_id):
        raise HTTPException(status_code=404, detail="Feed not found")


@app.post("/api/feeds/refresh-all", status_code=202)
def refresh_all():
    import threading
    threading.Thread(target=fetcher.fetch_all_feeds, daemon=True).start()
    return {"message": "Refresh started in background."}


@app.post("/api/feeds/{feed_id}/refresh", status_code=202)
def refresh_feed(feed_id: int):
    if not db.get_feed(feed_id):
        raise HTTPException(status_code=404, detail="Feed not found")
    import threading
    threading.Thread(target=fetcher.fetch_feed, args=(feed_id,), daemon=True).start()
    return {"message": f"Refresh started for feed {feed_id}."}


@app.post("/api/feeds/{feed_id}/read-all", status_code=204)
def mark_feed_read(feed_id: int):
    if not db.get_feed(feed_id):
        raise HTTPException(status_code=404, detail="Feed not found")
    db.mark_feed_read(feed_id)


# ---------------------------------------------------------------------------
# Article routes
# ---------------------------------------------------------------------------

@app.get("/api/articles")
def list_articles(
    feed_id: int | None = Query(default=None),
    q: str | None = Query(default=None),
    unread_only: bool = Query(default=False),
    limit: int = Query(default=40, ge=1, le=ARTICLE_LIMIT_MAX),
    offset: int = Query(default=0, ge=0),
):
    articles, total = db.get_articles(
        feed_id=feed_id,
        query=q,
        unread_only=unread_only,
        limit=limit,
        offset=offset,
    )
    return {"articles": articles, "total": total, "limit": limit, "offset": offset}


@app.get("/api/articles/{article_id}")
def get_article(article_id: int):
    article = db.get_article(article_id)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    return article


@app.post("/api/articles/{article_id}/read", status_code=204)
def mark_read(article_id: int, read: bool = Query(default=True)):
    db.set_read(article_id, read)


@app.post("/api/articles/read-all", status_code=204)
def mark_all_read():
    db.mark_all_read()


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

@app.get("/health")
def health():
    return {"status": "ok"}


# Static files — last so API routes win.
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
