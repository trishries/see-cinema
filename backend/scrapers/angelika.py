"""
Angelika Film Center (NYC) scraper — angelikafilmcenter.com/nyc
Multi-screen arthouse; the /nyc page lists current films.

Selector notes:
  - Film items: article.movie or div.movie-card or li.movie
  - Title: h2 a or .movie-title
  - Meta: .movie-meta or .details
  - Showtimes: .showtimes a, a.showtime
  - Badge: .label, .tag

Note: Angelika's site may use JavaScript to render showtime grids.
If this scraper returns empty, consider switching to Playwright.
The Fandango/Ticketmaster widget may need a separate API call.
"""
import re
import logging
from datetime import date
from .base import BaseScraper, FilmData, ShowtimeEntry

logger = logging.getLogger(__name__)

BASE_URL = "https://www.angelikafilmcenter.com"
SCRAPE_URL = BASE_URL + "/nyc"


class AngelikaScraper(BaseScraper):
    slug = "angelika"
    name = "Angelika"
    neighborhood = "SoHo"
    site_url = BASE_URL + "/nyc"

    def scrape_today(self) -> list[FilmData]:
        try:
            today = date.today().strftime("%Y-%m-%d")
            # Try date-filtered URL first
            page = self.soup(f"{SCRAPE_URL}?date={today}")
            films = self._parse_page(page)
            if not films:
                page = self.soup(SCRAPE_URL)
                films = self._parse_page(page)
            logger.info("[angelika] found %d films", len(films))
            return films
        except Exception as exc:
            self.log_error(exc)
            return []

    def _parse_page(self, page) -> list[FilmData]:
        films = []
        containers = (
            page.select("article.movie")
            or page.select("div.movie-card")
            or page.select("li.movie-listing")
            or page.select("div.film")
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
            or el.select_one(".movie-title, .film-title, .title")
        )
        if not title_el:
            return None
        title = title_el.get_text(strip=True)
        if not title:
            return None

        info_el = el.select_one(".movie-meta, .film-meta, .meta, .details, .info")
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

        synopsis_el = el.select_one(".synopsis, .description, .overview, p.movie-desc")
        synopsis = None
        if synopsis_el:
            text = synopsis_el.get_text(strip=True)
            if len(text) > 40:
                synopsis = text

        film_url = None
        link_el = el.select_one("h1 a, h2 a, h3 a, .movie-title a, a.movie-link")
        if link_el and link_el.get("href"):
            href = link_el["href"]
            film_url = href if href.startswith("http") else f"{BASE_URL}{href}"

        showtimes = []
        for st_el in el.select(
            "a.showtime, .showtimes a, .times a, a.showtime-link, a[href*='ticket'], a[href*='showtime']"
        ):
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
