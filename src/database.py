"""
SQLite layer for Pulsr.

All functions operate on a module-level connection pool (thread-local
connections via check_same_thread=False + a threading.Lock for writes).
"""

import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any

DB_PATH = Path("/app/data/pulsr.db")

_local = threading.local()
_write_lock = threading.Lock()

DEFAULT_FEEDS = [
    "https://news.ycombinator.com/rss",
    "https://www.docker.com/blog/feed/",
    "https://realpython.com/atom.xml",
    "https://planetpython.org/rss20.xml",
]


def _connect() -> sqlite3.Connection:
    if not hasattr(_local, "conn") or _local.conn is None:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        _local.conn = conn
    return _local.conn


@contextmanager
def _db():
    yield _connect()


def init_db() -> None:
    with _write_lock, _db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS feeds (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                url          TEXT    UNIQUE NOT NULL,
                title        TEXT,
                site_url     TEXT,
                last_fetched DATETIME,
                fetch_error  TEXT,
                created_at   DATETIME DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS articles (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                feed_id      INTEGER NOT NULL REFERENCES feeds(id) ON DELETE CASCADE,
                guid         TEXT    NOT NULL,
                title        TEXT,
                link         TEXT,
                summary      TEXT,
                published_at DATETIME,
                read         INTEGER DEFAULT 0,
                created_at   DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(feed_id, guid)
            );

            CREATE INDEX IF NOT EXISTS idx_articles_feed  ON articles(feed_id);
            CREATE INDEX IF NOT EXISTS idx_articles_read  ON articles(read);
            CREATE INDEX IF NOT EXISTS idx_articles_pub   ON articles(published_at DESC);

            CREATE VIRTUAL TABLE IF NOT EXISTS articles_fts
                USING fts5(title, summary, content=articles, content_rowid=id);

            CREATE TRIGGER IF NOT EXISTS articles_ai AFTER INSERT ON articles BEGIN
                INSERT INTO articles_fts(rowid, title, summary)
                VALUES (new.id, new.title, new.summary);
            END;

            CREATE TRIGGER IF NOT EXISTS articles_ad AFTER DELETE ON articles BEGIN
                INSERT INTO articles_fts(articles_fts, rowid, title, summary)
                VALUES ('delete', old.id, old.title, old.summary);
            END;

            CREATE TRIGGER IF NOT EXISTS articles_au AFTER UPDATE ON articles BEGIN
                INSERT INTO articles_fts(articles_fts, rowid, title, summary)
                VALUES ('delete', old.id, old.title, old.summary);
                INSERT INTO articles_fts(rowid, title, summary)
                VALUES (new.id, new.title, new.summary);
            END;
        """)
        conn.commit()


# ---------------------------------------------------------------------------
# Feeds
# ---------------------------------------------------------------------------

def get_feeds() -> list[dict[str, Any]]:
    with _db() as conn:
        rows = conn.execute("""
            SELECT f.*,
                   COUNT(CASE WHEN a.read = 0 THEN 1 END) AS unread_count,
                   COUNT(a.id) AS total_count
            FROM feeds f
            LEFT JOIN articles a ON a.feed_id = f.id
            GROUP BY f.id
            ORDER BY f.title COLLATE NOCASE
        """).fetchall()
        return [dict(r) for r in rows]


def get_feed(feed_id: int) -> dict[str, Any] | None:
    with _db() as conn:
        row = conn.execute("SELECT * FROM feeds WHERE id = ?", (feed_id,)).fetchone()
        return dict(row) if row else None


def add_feed(url: str) -> int:
    with _write_lock, _db() as conn:
        cur = conn.execute(
            "INSERT OR IGNORE INTO feeds (url) VALUES (?)", (url,)
        )
        conn.commit()
        if cur.lastrowid:
            return cur.lastrowid
        # Already exists — return existing id.
        row = conn.execute("SELECT id FROM feeds WHERE url = ?", (url,)).fetchone()
        return row["id"]


def update_feed_meta(feed_id: int, title: str, site_url: str, error: str | None) -> None:
    with _write_lock, _db() as conn:
        conn.execute(
            """UPDATE feeds SET title=?, site_url=?, fetch_error=?, last_fetched=CURRENT_TIMESTAMP
               WHERE id=?""",
            (title, site_url, error, feed_id),
        )
        conn.commit()


def delete_feed(feed_id: int) -> bool:
    with _write_lock, _db() as conn:
        cur = conn.execute("DELETE FROM feeds WHERE id = ?", (feed_id,))
        conn.commit()
        return cur.rowcount > 0


# ---------------------------------------------------------------------------
# Articles
# ---------------------------------------------------------------------------

def upsert_article(
    feed_id: int,
    guid: str,
    title: str,
    link: str,
    summary: str,
    published_at: str | None,
) -> None:
    with _write_lock, _db() as conn:
        conn.execute(
            """INSERT OR IGNORE INTO articles
               (feed_id, guid, title, link, summary, published_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (feed_id, guid, title, link, summary, published_at),
        )
        conn.commit()


def get_articles(
    feed_id: int | None = None,
    query: str | None = None,
    unread_only: bool = False,
    limit: int = 40,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    with _db() as conn:
        conditions: list[str] = []
        params: list[Any] = []

        if feed_id is not None:
            conditions.append("a.feed_id = ?")
            params.append(feed_id)
        if unread_only:
            conditions.append("a.read = 0")

        if query:
            # FTS search: join via rowid match.
            fts_ids = [
                r[0]
                for r in conn.execute(
                    "SELECT rowid FROM articles_fts WHERE articles_fts MATCH ? LIMIT 500",
                    (query,),
                ).fetchall()
            ]
            if not fts_ids:
                return [], 0
            placeholders = ",".join("?" * len(fts_ids))
            conditions.append(f"a.id IN ({placeholders})")
            params.extend(fts_ids)

        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""

        total = conn.execute(
            f"SELECT COUNT(*) FROM articles a {where}", params
        ).fetchone()[0]

        rows = conn.execute(
            f"""SELECT a.*, f.title AS feed_title
                FROM articles a
                JOIN feeds f ON f.id = a.feed_id
                {where}
                ORDER BY a.published_at DESC, a.id DESC
                LIMIT ? OFFSET ?""",
            params + [limit, offset],
        ).fetchall()

        return [dict(r) for r in rows], total


def get_article(article_id: int) -> dict[str, Any] | None:
    with _db() as conn:
        row = conn.execute(
            "SELECT a.*, f.title AS feed_title FROM articles a JOIN feeds f ON f.id=a.feed_id WHERE a.id=?",
            (article_id,),
        ).fetchone()
        return dict(row) if row else None


def set_read(article_id: int, read: bool) -> None:
    with _write_lock, _db() as conn:
        conn.execute("UPDATE articles SET read=? WHERE id=?", (int(read), article_id))
        conn.commit()


def mark_feed_read(feed_id: int) -> None:
    with _write_lock, _db() as conn:
        conn.execute("UPDATE articles SET read=1 WHERE feed_id=?", (feed_id,))
        conn.commit()


def mark_all_read() -> None:
    with _write_lock, _db() as conn:
        conn.execute("UPDATE articles SET read=1")
        conn.commit()


def feed_exists_empty() -> bool:
    """True if the feeds table has no rows."""
    with _db() as conn:
        return conn.execute("SELECT COUNT(*) FROM feeds").fetchone()[0] == 0
