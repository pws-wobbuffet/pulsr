# Pulsr

A minimal self-hosted RSS/Atom feed reader. Runs on a single `docker compose up --build`, stores everything in SQLite, and polls feeds automatically every 30 minutes.

```
┌─────────────┬──────────────────────┬─────────────────────────────┐
│  Feeds      │  Articles            │  Content                    │
│─────────────│──────────────────────│─────────────────────────────│
│ Hacker News │ > Ask HN: How do..   │ Ask HN: How do you handle.. │
│   30 unread │   Hacker News · 2h   │                             │
│             │                      │  Discussion about approaches │
│ Docker      │   Introducing Docker │  to managing state in...    │
│   10 unread │   Docker · 5h        │                             │
│             │                      │  [Read original ↗]          │
│ Real Python │   Python 3.13 guide  │                             │
│   50 unread │   Real Python · 1d   │                             │
└─────────────┴──────────────────────┴─────────────────────────────┘
```

## Features

- Add any RSS or Atom feed URL
- Background polling every 30 minutes
- Unread tracking with badge counts
- Full-text search across all articles (SQLite FTS5)
- Filter by unread only
- Mark individual, per-feed, or all articles as read
- Right-click a feed for quick actions (refresh, mark read, delete)
- Persisted across container restarts via a named Docker volume

## Quick start

```bash
git clone https://github.com/pws-wobbuffet/pulsr
cd pulsr
docker compose up --build
```

Open `http://localhost:8080` — or via Traefik at `http://pulsr.bot.pws.internal`.

Four default feeds are seeded on first run (Hacker News, Docker Blog, Real Python, Planet Python).

## Architecture

```
Browser (vanilla JS, no build step)
  │  REST polling
  ▼
FastAPI (Uvicorn, port 8080)
  ├─ /api/feeds        CRUD + refresh
  ├─ /api/articles     list, search, mark-read
  └─ /                 static SPA

APScheduler (background thread, 30 min interval)
  └─ feedparser → SQLite upsert

SQLite /app/data/pulsr.db  ← named Docker volume
  ├─ feeds
  ├─ articles
  └─ articles_fts (FTS5 virtual table)
```

## Configuration

| Variable           | Default | Description                        |
|--------------------|---------|------------------------------------|
| `ARTICLE_LIMIT_MAX`| `100`   | Max articles per API request       |

## Traefik integration

Already configured for the `proxy` network. Access at `http://pulsr.bot.pws.internal` with no port if Traefik is running.

## License

MIT
