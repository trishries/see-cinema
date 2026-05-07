"""
IFC Center scraper — ifccenter.com
The films page is server-side rendered (PHP/WordPress).

Selector notes:
  - Film cards: article.film or div.movie-card or li.film
  - Title: h2.entry-title a or .film-title
  - Info: .film-meta (e.g. "Robert Eggers · 2024 · 2h 12m")
  - Showtimes: .showtimes a, .showtime-link
  - Badge: look for "NOW PLAYING", "REVIVAL", "SPECIAL" in .label or .tag
"""
import re
import logging
from .base import BaseScraper, FilmData, ShowtimeEntry

logger = logging.getLogger(__name__)

SCRAPE_URL = "https://www.ifccenter.com/films/"


class IFCCenterScraper(BaseScraper):
    slug = "ifc"
    name = "IFC Center"
    neighborhood = "Greenwich Village"
    site_url = "https://www.ifccenter.com/films/"

    def scrape_today(self) -> list[FilmData]:
        try:
            page = self.soup(SCRAPE_URL)
            films = []

            containers = (
                page.select("article.film")
                or page.select("div.film-card")
                or page.select("li.film-listing")
                or page.select("article")
            )

            for c in containers:
                film = self._parse_container(c)
                if film and film.showtimes:
                    films.append(film)

            logger.info("[ifc] found %d films", len(films))
            return films

        except Exception as exc:
            self.log_error(exc)
            return []

    def _parse_container(self, el) -> FilmData | None:
        title_el = (
            el.select_one("h1 a, h2 a, h3 a, h1, h2, h3")
            or el.select_one(".film-title, .entry-title, .title")
        )
        if not title_el:
            return None
        title = title_el.get_text(strip=True)
        if not title:
            return None

        info_el = el.select_one(".film-meta, .film-info, .meta, .film-details, .directors")
        director, year, runtime = None, None, None
        if info_el:
            info = info_el.get_text(" ", strip=True)
            parts = [p.strip() for p in re.split(r"[·,|]", info)]
            for part in parts:
                if not year and self.parse_year(part):
                    year = self.parse_year(part)
                elif not runtime and self.parse_runtime(part):
                    runtime = self.parse_runtime(part)
                elif not director and part and not self.parse_year(part):
                    director = part

        badge = self.detect_badge(el)

        synopsis_el = el.select_one(".synopsis, .film-description, .excerpt, p")
        synopsis = None
        if synopsis_el:
            text = synopsis_el.get_text(strip=True)
            if len(text) > 30:  # skip very short fragments
                synopsis = text

        film_url = None
        link_el = el.select_one("h1 a, h2 a, h3 a, .film-title a, a.film-link, a.entry-link")
        if link_el and link_el.get("href"):
            href = link_el["href"]
            film_url = href if href.startswith("http") else f"https://www.ifccenter.com{href}"

        showtimes = []
        for st_el in el.select("a.showtime, .showtimes a, .times a, a[href*='ticket'], a[href*='showtime']"):
            raw = st_el.get_text(strip=True)
            t = self.normalize_time(raw)
            if t:
                url = st_el.get("href", "")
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
