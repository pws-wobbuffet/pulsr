# TODO.md

### Phase 1 — Scaffold
- [x] 1. Init repo, write DECISIONS.md / ARCHITECTURE.md / TODO.md
- [x] 2. Commit architecture docs

### Phase 2 — Backend
- [x] 3. requirements.txt
- [x] 4. src/database.py — schema, CRUD, FTS
- [x] 5. src/fetcher.py — feedparser wrapper
- [x] 6. src/scheduler.py — APScheduler 30-min job
- [x] 7. src/main.py — FastAPI routes + lifespan
- [x] 8. Dockerfile + docker-compose.yml + .env.example
- [x] 9. Smoke-test: docker compose up --build, seed feeds load

### Phase 3 — Frontend
- [x] 10. src/static/index.html — shell, CSS, two-pane layout
- [x] 11. Feed sidebar: list, add, delete, unread badge
- [x] 12. Article list pane: pagination, search, mark-read
- [x] 13. Article content pane: summary + original link
- [x] 14. End-to-end manual test

### Phase 4 — Docs + quality gate
- [x] 15. README.md
- [x] 16. Full quality gate checklist
- [x] 17. Fix any issues

### Phase 5 — Publish
- [x] 18. gh repo create + push
- [x] 19. gh release create v0.1.0
- [x] 20. Print repo URL

### Deferred
- Full article HTML scraping (requires scraper + legal considerations)
- OPML import/export
- Per-feed polling interval
- Favicon fetching per feed
