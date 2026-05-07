"""
Base scraper class with shared utilities.
"""
import re
import logging
from dataclasses import dataclass, field
from datetime import date
from typing import Optional

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

# Matches "3:00pm", "3:00 PM", "3pm", "15:00", "3:00"
TIME_RE = re.compile(
    r"\b(\d{1,2}(?::\d{2})?\s*(?:am|pm)?)\b",
    re.IGNORECASE,
)

# Matches a 4-digit year between 1900–2029
YEAR_RE = re.compile(r"\b(19\d{2}|20[0-2]\d)\b")

# Matches duration like "2h 30m", "1h", "90 min", "90m"
RUNTIME_RE = re.compile(
    r"\b(?:(\d+)h\s*(?:(\d+)m)?|(\d+)\s*min(?:s|utes)?)\b",
    re.IGNORECASE,
)


@dataclass
class ShowtimeEntry:
    time: str
    ticket_url: str = ""


@dataclass
class FilmData:
    title: str
    director: Optional[str] = None
    year: Optional[str] = None
    runtime: Optional[str] = None
    badge: Optional[str] = None   # "new" | "revival" | "series" | "special"
    synopsis: Optional[str] = None
    film_url: Optional[str] = None
    showtimes: list[ShowtimeEntry] = field(default_factory=list)


class BaseScraper:
    slug: str = ""
    name: str = ""
    neighborhood: str = ""
    site_url: str = ""

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(HEADERS)

    def get(self, url: str, **kwargs) -> requests.Response:
        resp = self.session.get(url, timeout=20, **kwargs)
        resp.raise_for_status()
        return resp

    def soup(self, url: str, **kwargs) -> BeautifulSoup:
        resp = self.get(url, **kwargs)
        return BeautifulSoup(resp.text, "lxml")

    def scrape_today(self) -> list[FilmData]:
        """Override in each subclass. Returns list of FilmData for today."""
        raise NotImplementedError

    # ── Parsing helpers ──────────────────────────────────────────────────

    def parse_runtime(self, text: str) -> Optional[str]:
        """Convert raw text to '2h 30m' format, or None."""
        m = RUNTIME_RE.search(text)
        if not m:
            return None
        if m.group(1):  # matched Xh Ym
            h, mins = m.group(1), m.group(2) or "0"
            if mins == "0":
                return f"{h}h"
            return f"{h}h {mins}m"
        if m.group(3):  # matched X min
            total = int(m.group(3))
            h, mins = divmod(total, 60)
            if mins:
                return f"{h}h {mins}m"
            return f"{h}h"
        return None

    def parse_year(self, text: str) -> Optional[str]:
        m = YEAR_RE.search(text)
        return m.group(1) if m else None

    def normalize_time(self, raw: str) -> Optional[str]:
        """Normalize a showtime string to '3:00pm' format."""
        raw = raw.strip().lower().replace(" ", "")
        if not raw:
            return None
        # Already clean: "3:00pm", "11:30am"
        m = re.match(r"^(\d{1,2}):(\d{2})(am|pm)$", raw)
        if m:
            return f"{m.group(1)}:{m.group(2)}{m.group(3)}"
        # "3pm" → "3:00pm"
        m = re.match(r"^(\d{1,2})(am|pm)$", raw)
        if m:
            return f"{m.group(1)}:00{m.group(2)}"
        # "15:30" 24h → "3:30pm"
        m = re.match(r"^(\d{1,2}):(\d{2})$", raw)
        if m:
            h, mins = int(m.group(1)), m.group(2)
            if h >= 12:
                suffix = "pm"
                if h > 12:
                    h -= 12
            else:
                suffix = "am"
                if h == 0:
                    h = 12
            return f"{h}:{mins}{suffix}"
        return raw or None

    def detect_badge(self, el) -> Optional[str]:
        """Sniff the badge type from element text/classes."""
        text = (el.get("class", []) if hasattr(el, "get") else [])
        text = " ".join(text).lower() + " " + el.get_text(" ", strip=True).lower()
        if "revival" in text:
            return "revival"
        if "series" in text or "retrospective" in text or "program" in text:
            return "series"
        if "special" in text:
            return "special"
        if "new" in text:
            return "new"
        return None

    def log_error(self, exc: Exception):
        logger.error("[%s] scrape failed: %s", self.slug, exc, exc_info=True)
