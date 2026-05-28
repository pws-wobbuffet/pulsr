# DECISIONS.md

## Phase 0 — Ideation

### Candidate Ideas

#### Idea 1: Pulsr — Minimal RSS Reader (SELECTED)
- **Description:** Self-hosted RSS/Atom feed reader with background polling, unread tracking, full-text search, and a clean two-pane reading UI.
- **Tech stack:** Python 3.11 + FastAPI + feedparser + APScheduler + SQLite (stdlib) + vanilla JS
- **Score:** 88/100

#### Idea 2: HookCatcher — Webhook Inspector
- **Description:** Captures incoming webhooks, stores request metadata and body, lets you inspect and replay via web UI with SSE real-time updates.
- **Score:** 86/100 — strong, deferred for next session.

#### Idea 3: PiPulse — Raspberry Pi Host Metrics
- **Description:** Collects Pi-level CPU, temperature, memory, disk, and network metrics every 30 s, stores in SQLite, renders time-series charts.
- **Score:** 84/100 — good complement to DockerWatch, deferred.

---

## Decision: Pulsr selected

**Rationale:** Highest score. Daily-use tool (background feed polling keeps it warm), technically interesting (scheduler, FTS, multi-pane UI), and completely self-contained — feedparser works against any RSS/Atom URL with no API keys.

---

## Build-phase decisions

### D-001: Use stdlib sqlite3 (no ORM)
**Decision:** Raw `sqlite3` module with helper functions instead of SQLAlchemy or Tortoise.
**Rationale:** No ARM64 binary compatibility concerns, fewer dependencies, and the schema is simple enough that hand-written SQL is cleaner than an ORM.

### D-002: APScheduler 3.x (not 4.x)
**Decision:** Pin `APScheduler==3.10.4`.
**Rationale:** APScheduler 4.x changed the API significantly and is still in beta. 3.x is stable, widely used, and simpler to integrate with FastAPI lifespan.

### D-003: Store article summary in SQLite; link to original for full text
**Decision:** Store `summary` from the feed (usually truncated). The article preview panel shows the summary and provides a "Read original" link.
**Rationale:** Storing full article HTML would require scraping (network, legal complexity). Feed summaries are sufficient for triage; full content is one click away.

### D-004: SQLite FTS5 for search
**Decision:** Use a `fts5` virtual table mirroring `articles(title, summary)`. Updated via triggers.
**Rationale:** FTS5 is built into Python's sqlite3 on Debian and gives fast full-text search without any additional service.

### D-005: Persist SQLite file in a named Docker volume
**Decision:** Mount a Docker named volume at `/app/data/` for the SQLite file.
**Rationale:** Container restarts and image rebuilds preserve feed subscriptions and read state.

### D-006: Seed with 4 default feeds on first run
**Decision:** If the database is empty, insert 4 well-known tech RSS feeds and fetch them immediately.
**Rationale:** Gives a working demo out of the box; user sees real content without manual setup.
