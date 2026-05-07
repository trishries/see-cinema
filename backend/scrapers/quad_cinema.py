"""
Quad Cinema scraper — quadcinema.com
The /movies/ page lists current and upcoming films.

Selector notes:
  - Film cards: article.movie or div.movie-card or li.movie
  - Title: h2.movie-title a or .title
  - Meta: .movie-meta (e.g. "Aleksei German · 2013 · 2h 57m")
  - Showtimes: .showtimes a, a.showtime-button
  - Badge: .movie-tag, .label (Revival / Special Engagement)
"""
import re
import logging
from .base import BaseScraper, FilmData, ShowtimeEntry

logger = logging.getLogger(__name__)

SCRAPE_URL = "https://quadcinema.com/movies/"


class QuadCinemaScraper(BaseScraper):
    slug = "quad"
    name = "Quad Cinema"
    neighborhood = "Greenwich Village"
    site_url = "https://quadcinema.com/movies/"

    def scrape_today(self) -> list[FilmData]:
        try:
            page = self.soup(SCRAPE_URL)
            films = []

            containers = (
                page.select("article.movie")
                or page.select("div.movie-card")
                or page.select("li.movie")
                or page.select("article")
            )

            for c in containers:
                # Skip "coming soon" entries that have no showtimes yet
                film = self._parse_container(c)
                if film and film.showtimes:
                    films.append(film)

            logger.info("[quad] found %d films", len(films))
            return films

        except Exception as exc:
            self.log_error(exc)
            return []

    def _parse_container(self, el) -> FilmData | None:
        title_el = (
            el.select_one("h1 a, h2 a, h3 a")
            or el.select_one("h1, h2, h3")
            or el.select_one(".movie-title, .title, .film-title")
        )
        if not title_el:
            return None
        title = title_el.get_text(strip=True)
        if not title:
            return None

        info_el = el.select_one(".movie-meta, .film-meta, .meta, .info, .details")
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

        synopsis_el = el.select_one(".synopsis, .description, .excerpt, p.movie-desc")
        synopsis = None
        if synopsis_el:
            text = synopsis_el.get_text(strip=True)
            if len(text) > 30:
                synopsis = text

        film_url = None
        link_el = el.select_one("h1 a, h2 a, h3 a, .movie-title a, a.movie-link")
        if link_el and link_el.get("href"):
            href = link_el["href"]
            film_url = href if href.startswith("http") else f"https://quadcinema.com{href}"

        showtimes = []
        for st_el in el.select("a.showtime, .showtimes a, .times a, a.showtime-button, a[href*='ticket']"):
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
