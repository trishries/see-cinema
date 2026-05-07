"""
SQLite database layer — no ORM, raw sqlite3.
Schema: showtimes (one row per film×time) + scrape_log (one row per venue).
"""
import sqlite3
import logging
from contextlib import contextmanager
from datetime import datetime, date
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "cinema.db"

logger = logging.getLogger(__name__)

CREATE_SQL = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS showtimes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    venue_slug  TEXT    NOT NULL,
    film_title  TEXT    NOT NULL,
    director    TEXT,
    year        TEXT,
    runtime     TEXT,
    badge       TEXT,
    synopsis    TEXT,
    film_url    TEXT,
    showdate    TEXT    NOT NULL,   -- YYYY-MM-DD
    showtime    TEXT    NOT NULL,   -- e.g. "3:00pm"
    ticket_url  TEXT,
    scraped_at  TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_st_date  ON showtimes(showdate);
CREATE INDEX IF NOT EXISTS idx_st_venue ON showtimes(venue_slug, showdate);

CREATE TABLE IF NOT EXISTS scrape_log (
    venue_slug   TEXT PRIMARY KEY,
    last_scraped TEXT,
    status       TEXT,   -- "ok" | "error" | "empty"
    film_count   INTEGER DEFAULT 0,
    error_msg    TEXT
);
"""


def init_db():
    with get_db() as conn:
        conn.executescript(CREATE_SQL)
    logger.info("DB initialised at %s", DB_PATH)


@contextmanager
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ── Write ──────────────────────────────────────────────────────────────────

def upsert_films(venue_slug: str, films, showdate: str):
    """
    Atomically replace today's rows for a venue, then insert fresh data.
    `films` is a list of FilmData objects from the scraper.
    """
    now = datetime.utcnow().isoformat()
    rows = []
    for film in films:
        for st in film.showtimes:
            rows.append((
                venue_slug,
                film.title,
                film.director,
                film.year,
                film.runtime,
                film.badge,
                film.synopsis,
                film.film_url,
                showdate,
                st.time,
                st.ticket_url or None,
                now,
            ))

    with get_db() as conn:
        conn.execute(
            "DELETE FROM showtimes WHERE venue_slug=? AND showdate=?",
            (venue_slug, showdate),
        )
        conn.executemany(
            """INSERT INTO showtimes
               (venue_slug, film_title, director, year, runtime, badge,
                synopsis, film_url, showdate, showtime, ticket_url, scraped_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            rows,
        )

    return len(rows)


def log_scrape(venue_slug: str, status: str, film_count: int = 0, error_msg: str = None):
    now = datetime.utcnow().isoformat()
    with get_db() as conn:
        conn.execute(
            """INSERT INTO scrape_log (venue_slug, last_scraped, status, film_count, error_msg)
               VALUES (?,?,?,?,?)
               ON CONFLICT(venue_slug) DO UPDATE SET
                 last_scraped=excluded.last_scraped,
                 status=excluded.status,
                 film_count=excluded.film_count,
                 error_msg=excluded.error_msg""",
            (venue_slug, now, status, film_count, error_msg),
        )


# ── Read ───────────────────────────────────────────────────────────────────

def get_showtimes_by_date(showdate: str) -> dict:
    """
    Returns {venue_slug: [film_dict, ...]} for a given date.
    Films are deduplicated; showtimes collected into a list.
    """
    with get_db() as conn:
        rows = conn.execute(
            """SELECT venue_slug, film_title, director, year, runtime,
                      badge, synopsis, film_url, showtime, ticket_url
               FROM showtimes
               WHERE showdate = ?
               ORDER BY venue_slug, film_title, showtime""",
            (showdate,),
        ).fetchall()

    # Group by venue → film
    result: dict[str, list] = {}
    for row in rows:
        slug = row["venue_slug"]
        if slug not in result:
            result[slug] = []
        venue_films = result[slug]

        # Find existing film entry
        film_entry = next(
            (f for f in venue_films if f["title"] == row["film_title"]),
            None,
        )
        if film_entry is None:
            film_entry = {
                "title": row["film_title"],
                "director": row["director"],
                "year": row["year"],
                "runtime": row["runtime"],
                "type": row["badge"],
                "synopsis": row["synopsis"],
                "film_url": row["film_url"],
                "times": [],
                "ticket_urls": [],
            }
            venue_films.append(film_entry)

        film_entry["times"].append(row["showtime"])
        film_entry["ticket_urls"].append(row["ticket_url"] or "")

    return result


def get_scrape_status() -> list[dict]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT venue_slug, last_scraped, status, film_count, error_msg FROM scrape_log"
        ).fetchall()
    return [dict(r) for r in rows]
