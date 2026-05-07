"""
SEE CINEMA — FastAPI backend
  GET  /api/showtimes?date=YYYY-MM-DD   → venues + films + showtimes
  GET  /api/status                       → per-venue last-scraped info
  POST /api/refresh                      → trigger immediate scrape
  GET  /                                 → serve frontend index.html
"""
import logging
import sys
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

# Ensure the backend package is importable when running from project root
sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.database import init_db, get_showtimes_by_date, get_scrape_status
from backend.scheduler import start_scheduler, stop_scheduler, run_all_scrapers

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("see-cinema")

# Venue metadata (order controls display order in UI)
VENUES = [
    {"slug": "filmforum",  "name": "Film Forum",             "neighborhood": "SoHo",             "url": "https://filmforum.org/films"},
    {"slug": "ifc",        "name": "IFC Center",             "neighborhood": "Greenwich Village", "url": "https://www.ifccenter.com/films/"},
    {"slug": "anthology",  "name": "Anthology Film Archives","neighborhood": "East Village",      "url": "https://anthologyfilmarchives.org/film_screenings"},
    {"slug": "quad",       "name": "Quad Cinema",            "neighborhood": "Greenwich Village", "url": "https://quadcinema.com/movies/"},
    {"slug": "paris",      "name": "Paris Theater",          "neighborhood": "Midtown",           "url": "https://paristheaternyc.com/"},
    {"slug": "metrograph", "name": "Metrograph",             "neighborhood": "Lower East Side",   "url": "https://metrograph.com/calendar/"},
    {"slug": "angelika",   "name": "Angelika",               "neighborhood": "SoHo",             "url": "https://www.angelikafilmcenter.com/nyc"},
]
VENUE_MAP = {v["slug"]: v for v in VENUES}

FRONTEND_DIR = Path(__file__).parent.parent / "frontend"

_refresh_in_progress = False


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    scheduler = start_scheduler()
    # Kick off initial scrape in background (don't block startup)
    import threading
    t = threading.Thread(target=run_all_scrapers, daemon=True)
    t.start()
    yield
    stop_scheduler()


app = FastAPI(title="SEE CINEMA", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


# ── API routes ──────────────────────────────────────────────────────────────

@app.get("/api/showtimes")
def showtimes(date_param: str = None):
    """Return today's (or given date's) showtimes grouped by venue."""
    target_date = date_param or date.today().isoformat()
    try:
        date.fromisoformat(target_date)
    except ValueError:
        raise HTTPException(400, "date must be YYYY-MM-DD")

    raw = get_showtimes_by_date(target_date)
    status_rows = {r["venue_slug"]: r for r in get_scrape_status()}

    venues_out = []
    for v in VENUES:
        slug = v["slug"]
        log = status_rows.get(slug, {})
        venues_out.append({
            **v,
            "films": raw.get(slug, []),
            "last_scraped": log.get("last_scraped"),
            "scrape_status": log.get("status"),
        })

    return {
        "date": target_date,
        "venues": venues_out,
    }


@app.get("/api/status")
def scrape_status():
    return {"venues": get_scrape_status()}


@app.post("/api/refresh")
async def refresh(background_tasks: BackgroundTasks):
    """Trigger an immediate scrape of all venues (runs in background)."""
    global _refresh_in_progress
    if _refresh_in_progress:
        return {"status": "already_running"}
    _refresh_in_progress = True

    def _run():
        global _refresh_in_progress
        try:
            run_all_scrapers()
        finally:
            _refresh_in_progress = False

    background_tasks.add_task(_run)
    return {"status": "started"}


# ── Frontend static files ────────────────────────────────────────────────────

if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

    @app.get("/")
    def root():
        return FileResponse(FRONTEND_DIR / "index.html")

    # Catch-all so direct URL navigation still serves index.html
    @app.get("/{full_path:path}")
    def spa_fallback(full_path: str):
        requested = FRONTEND_DIR / full_path
        if requested.exists() and requested.is_file():
            return FileResponse(requested)
        return FileResponse(FRONTEND_DIR / "index.html")
