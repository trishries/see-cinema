"""
Film Forum scraper — filmforum.org
Targets the "Now Showing" page which is server-side rendered.

Selector notes (update if site redesigns):
  - Each film: article.showing or div.film-listing
  - Title: h2 > a or .film-title
  - Info line: .film-info or .directors  (e.g. "Chantal Akerman · 1975 · 3h 21m")
  - Showtimes: div.showtimes a or span.showtime
  - Badge keywords in class names or text: Revival, Series, New
"""
import re
import logging
from bs4 import BeautifulSoup
from .base import BaseScraper, FilmData, ShowtimeEntry

logger = logging.getLogger(__name__)

SCRAPE_URL = "https://filmforum.org/now-showing"


class FilmForumScraper(BaseScraper):
    slug = "filmforum"
    name = "Film Forum"
    neighborhood = "SoHo"
    site_url = "https://filmforum.org/films"

    def scrape_today(self) -> list[FilmData]:
        try:
            page = self.soup(SCRAPE_URL)
            films = []

            # Film Forum wraps each showing in an article or a section div.
            # Try multiple container selectors in priority order.
            containers = (
                page.select("article.showing")
                or page.select("div.film-listing")
                or page.select("div.showing")
                or page.select("section.film")
                or page.select("div.now-playing-film")
            )

            if not containers:
                # Fallback: look for any element containing a showtime pattern
                containers = [
                    el for el in page.select("article, .film, .program")
                    if el.select("a[href*='ticket'], .showtime, time")
                ]

            for c in containers:
                film = self._parse_container(c)
                if film and film.showtimes:
                    films.append(film)

            logger.info("[filmforum] found %d films", len(films))
            return films

        except Exception as exc:
            self.log_error(exc)
            return []

    def _parse_container(self, el) -> FilmData | None:
        # Title
        title_el = (
            el.select_one("h1 a, h2 a, h3 a")
            or el.select_one("h1, h2, h3")
            or el.select_one(".film-title, .title")
        )
        if not title_el:
            return None
        title = title_el.get_text(strip=True)
        if not title or len(title) < 2:
            return None

        # Info line: "Chantal Akerman · 1975 · 3h 21m"
        info_el = (
            el.select_one(".film-info, .film-meta, .directors, .byline, .subtitle")
            or el.select_one("p.info, p.meta, .credit")
        )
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

        # Badge
        badge = self.detect_badge(el)
        if not badge:
            # Film Forum often labels revival/series in the title or a nearby span
            label_el = el.select_one(".label, .badge, .tag, .format-tag")
            if label_el:
                badge = self.detect_badge(label_el)

        # Synopsis
        synopsis_el = el.select_one(".synopsis, .description, .film-description, p.desc")
        synopsis = synopsis_el.get_text(strip=True) if synopsis_el else None

        # Film link
        film_url = None
        link_el = el.select_one("h1 a, h2 a, h3 a, .film-title a, a.film-link")
        if link_el and link_el.get("href"):
            href = link_el["href"]
            film_url = href if href.startswith("http") else f"https://filmforum.org{href}"

        # Showtimes
        showtimes = []
        for st_el in el.select(".showtimes a, a.showtime, .times a, .screening-time a, span.showtime"):
            raw = st_el.get_text(strip=True)
            t = self.normalize_time(raw)
            if t:
                url = st_el.get("href", "")
                if url and not url.startswith("http"):
                    url = f"https://filmforum.org{url}"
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
