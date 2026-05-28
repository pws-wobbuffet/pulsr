# ARCHITECTURE.md

## Pulsr — System Architecture

### Overview

Single-container RSS reader. A background scheduler fetches feeds on a fixed interval; the FastAPI backend serves the JSON API and static dashboard; SQLite persists everything.

```
Browser (vanilla JS)
  │  GET /api/feeds
  │  GET /api/articles?feed_id=&q=
  │  POST /api/feeds  (add feed)
  │  POST /api/articles/{id}/read
  ▼
┌──────────────────────────────────────────┐
│  pulsr container                         │
│                                          │
│  Uvicorn (port 8080)                     │
│    └─ FastAPI app (src/main.py)          │
│         ├─ /api/*  (JSON REST)           │
│         └─ /       (static HTML)         │
│                                          │
│  APScheduler (background thread)         │
│    └─ fetch_all_feeds() every 30 min     │
│         └─ src/fetcher.py (feedparser)   │
│                                          │
│  src/database.py (sqlite3)               │
│    └─ /app/data/pulsr.db  ◄── volume    │
└──────────────────────────────────────────┘
       │ HTTP
       ▼
  RSS/Atom feeds on the internet
```

### Database Schema

```sql
feeds    (id, url, title, site_url, last_fetched, fetch_error, created_at)
articles (id, feed_id→feeds, guid, title, link, summary, published_at, read, created_at)
articles_fts  -- FTS5 virtual table on (title, summary), kept in sync via triggers
```

### Components

| File | Role |
|---|---|
| `src/main.py` | FastAPI app, lifespan (init DB + start scheduler) |
| `src/database.py` | All SQLite operations; schema init; FTS triggers |
| `src/fetcher.py` | feedparser wrapper; upserts articles; updates feed metadata |
| `src/scheduler.py` | APScheduler setup; 30-min interval job |
| `src/static/index.html` | Two-pane SPA: feed sidebar + article list/content |

### API Surface

```
GET  /api/feeds                         list feeds + unread counts
POST /api/feeds                         add feed {url}
DELETE /api/feeds/{id}                  remove feed + cascade articles
POST /api/feeds/{id}/refresh            manual refresh
POST /api/feeds/refresh-all             refresh all feeds

GET  /api/articles?feed_id=&q=&read=&limit=&offset=
GET  /api/articles/{id}
POST /api/articles/{id}/read            toggle read state
POST /api/feeds/{id}/read-all           mark feed articles as read
POST /api/articles/read-all             mark all as read

GET  /health
```

### Riskiest Assumption

Some RSS feeds use non-standard date formats that feedparser may parse incorrectly, producing wrong `published_at` values. Mitigated by defaulting to `CURRENT_TIMESTAMP` when parsing fails.
