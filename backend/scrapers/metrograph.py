"""
Metrograph scraper — metrograph.com
The calendar page at /calendar/ is server-side rendered.

Selector notes:
  - Film items: div.film-listing or li.film or article.screening
  - Title: h2.film-title a or .title
  - Meta: .film-meta (director · year · runtime)
  - Showtimes: .screenings a, a.screening-time, a.time
  - Badge: .tag-revival, .tag-series, etc.

Note: If metrograph.com migrates to a JS-heavy SPA, replace requests
with playwright.sync_api (see README) and call page.content() after
page.wait_for_selector('.film-listing').
"""
import re
import logging
from datetime import date
from .base import BaseScraper, FilmData, ShowtimeEntry

logger = logging.getLogger(__name__)

BASE_URL = "https://metrograph.com"
CALENDAR_URL = BASE_URL + "/calendar/"


class MetrographScraper(BaseScraper):
    slug = "metrograph"
    name = "Metrograph"
    neighborhood = "Lower East Side"
    site_url = "https://metrograph.com/calendar/"

    def scrape_today(self) -> list[FilmData]:
        try:
            # Try calendar page filtered to today
            today = date.today().strftime("%Y-%m-%d")
            page = self.soup(f"{CALENDAR_URL}?date={today}")
            films = self._parse_page(page)
            if not films:
                # Fall back to unfiltered calendar
                page = self.soup(CALENDAR_URL)
                films = self._parse_page(page)
            logger.info("[metrograph] found %d films", len(films))
            return films
        except Exception as exc:
            self.log_error(exc)
            return []

    def _parse_page(self, page) -> list[FilmData]:
        films = []

        containers = (
            page.select("div.film-listing")
            or page.select("li.film")
            or page.select("article.screening")
            or page.select("div.calendar-item")
            or page.select("article")
        )

        for c in containers:
            film = self._parse_container(c)
            if film and film.showtimes:
                films.append(film)

        return films

    def _parse_container(self, el) -> FilmData | None:
        title_el = (
            el.select_one("h1 a, h2 a, h3 a")
            or el.select_one("h1, h2, h3")
            or el.select_one(".film-title, .title")
        )
        if not title_el:
            return None
        title = title_el.get_text(strip=True)
        if not title:
            return None

        info_el = el.select_one(".film-meta, .film-info, .meta, .credits, .director")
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

        badge = self.detect_badge(el)

        synopsis_el = el.select_one(".synopsis, .description, .film-description, p.desc")
        synopsis = None
        if synopsis_el:
            text = synopsis_el.get_text(strip=True)
            if len(text) > 30:
                synopsis = text

        film_url = None
        link_el = el.select_one("h1 a, h2 a, h3 a, .film-title a, a.film-link")
        if link_el and link_el.get("href"):
            href = link_el["href"]
            film_url = href if href.startswith("http") else f"{BASE_URL}{href}"

        showtimes = []
        for st_el in el.select(
            ".screenings a, a.screening-time, .showtimes a, .times a, a.time, a[href*='ticket']"
        ):
            raw = st_el.get_text(strip=True)
            t = self.normalize_time(raw)
            if t:
                url = st_el.get("href", "")
                if url and not url.startswith("http"):
                    url = f"{BASE_URL}{url}"
                showtimes.append(ShowtimeEntry(time=t, ticket_url=url))

        return FilmData(
            title=title,
            director=director,
            year=year,
            runtime=runtime,
            badge=badge,
            synopsis=synopsis,
            film_url=film_url,
            showtimes=showtimes,
        )
