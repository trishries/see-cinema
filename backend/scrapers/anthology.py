"""
Anthology Film Archives scraper — anthologyfilmarchives.org
Uses a calendar view; we fetch today's screenings.

URL pattern:  /film_screenings/calendar?view_date=YYYY-MM-DD
Each screening row contains film title, time, and optional series label.

Selector notes:
  - Screening items: .screening or tr.screening or div.event
  - Time: .screening-time, td.time, .time
  - Title: .film-title a, .title a, h3 a
  - Series label: .series-name, .program-title
"""
import re
import logging
from datetime import date
from urllib.parse import urlencode
from .base import BaseScraper, FilmData, ShowtimeEntry

logger = logging.getLogger(__name__)

BASE_URL = "https://anthologyfilmarchives.org"
CALENDAR_URL = BASE_URL + "/film_screenings/calendar"


class AnthologyScraper(BaseScraper):
    slug = "anthology"
    name = "Anthology Film Archives"
    neighborhood = "East Village"
    site_url = "https://anthologyfilmarchives.org/film_screenings"

    def scrape_today(self) -> list[FilmData]:
        try:
            today = date.today().strftime("%Y-%m-%d")
            url = f"{CALENDAR_URL}?view_date={today}"
            page = self.soup(url)
            return self._parse_calendar(page)
        except Exception as exc:
            self.log_error(exc)
            return []

    def _parse_calendar(self, page) -> list[FilmData]:
        # Anthology groups screenings by day; merge films with same title.
        films_by_title: dict[str, FilmData] = {}

        # Try multiple selector patterns used by their calendar
        screening_els = (
            page.select("div.screening")
            or page.select("li.screening")
            or page.select("div.event")
            or page.select("tr.screening")
        )

        for el in screening_els:
            title_el = (
                el.select_one(".film-title a, .title a, h3 a, h4 a")
                or el.select_one(".film-title, h3, h4, .title")
            )
            if not title_el:
                continue
            title = title_el.get_text(strip=True)
            if not title:
                continue

            # Time
            time_el = el.select_one(".screening-time, .time, td.time, time, .showtime")
            raw_time = time_el.get_text(strip=True) if time_el else ""
            t = self.normalize_time(raw_time)

            # Ticket URL
            ticket_el = el.select_one("a[href*='ticket'], a.buy-ticket, a.tickets")
            ticket_url = ticket_el["href"] if ticket_el and ticket_el.get("href") else ""

            # Film-level info (director / year / runtime)
            info_el = el.select_one(".film-info, .film-meta, .meta, .director, .credit")
            director, year, runtime = None, None, None
            if info_el:
                info = info_el.get_text(" ", strip=True)
                parts = [p.strip() for p in re.split(r"[·,|/]", info)]
                for part in parts:
                    if not year and self.parse_year(part):
                        year = self.parse_year(part)
                    elif not runtime and self.parse_runtime(part):
                        runtime = self.parse_runtime(part)
                    elif not director and part and not self.parse_year(part):
                        director = part

            # Badge — Anthology mainly runs series/programs
            badge = self.detect_badge(el) or "series"

            # Synopsis
            synopsis_el = el.select_one(".synopsis, .description, p.desc")
            synopsis = synopsis_el.get_text(strip=True) if synopsis_el else None

            # Film URL
            film_url = None
            link_el = title_el if title_el.name == "a" else el.select_one("h3 a, h4 a, .film-title a")
            if link_el and link_el.get("href"):
                href = link_el["href"]
                film_url = href if href.startswith("http") else f"{BASE_URL}{href}"

            # Group showtimes by film title
            if title not in films_by_title:
                films_by_title[title] = FilmData(
                    title=title,
                    director=director,
                    year=year,
                    runtime=runtime,
                    badge=badge,
                    synopsis=synopsis,
                    film_url=film_url,
                    showtimes=[],
                )
            if t:
                films_by_title[title].showtimes.append(ShowtimeEntry(time=t, ticket_url=ticket_url))

        result = [f for f in films_by_title.values() if f.showtimes]
        logger.info("[anthology] found %d films", len(result))
        return result
