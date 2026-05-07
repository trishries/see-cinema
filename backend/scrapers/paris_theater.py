"""
Paris Theater scraper — paristheaternyc.com
One-screen theater; usually one film at a time.
Their site is minimal and server-side rendered.

Selector notes:
  - Film container: main article, div.film, .now-playing, section.film
  - Title: h1, h2, .film-title
  - Meta: .film-info, .details
  - Showtimes: .showtimes a, .screening-time, a.time
"""
import re
import logging
from .base import BaseScraper, FilmData, ShowtimeEntry

logger = logging.getLogger(__name__)

SCRAPE_URL = "https://paristheaternyc.com/"


class ParisTheaterScraper(BaseScraper):
    slug = "paris"
    name = "Paris Theater"
    neighborhood = "Midtown"
    site_url = "https://paristheaternyc.com/"

    def scrape_today(self) -> list[FilmData]:
        try:
            page = self.soup(SCRAPE_URL)
            films = []

            containers = (
                page.select("article.film")
                or page.select("div.now-playing")
                or page.select("section.film")
                or page.select("div.film")
                or [page.select_one("main")]
            )
            containers = [c for c in containers if c]

            for c in containers:
                film = self._parse_container(c)
                if film and film.showtimes:
                    films.append(film)

            # Paris often shows only one film — deduplicate
            seen = set()
            unique = []
            for f in films:
                if f.title not in seen:
                    seen.add(f.title)
                    unique.append(f)

            logger.info("[paris] found %d films", len(unique))
            return unique

        except Exception as exc:
            self.log_error(exc)
            return []

    def _parse_container(self, el) -> FilmData | None:
        title_el = (
            el.select_one("h1, h2, h3")
            or el.select_one(".film-title, .title, .movie-title")
        )
        if not title_el:
            return None
        title = title_el.get_text(strip=True)
        if not title or len(title) < 2:
            return None

        info_el = el.select_one(".film-info, .film-meta, .details, .info, .director")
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

        synopsis_el = el.select_one(".synopsis, .description, .overview, p")
        synopsis = None
        if synopsis_el:
            text = synopsis_el.get_text(strip=True)
            if len(text) > 40:
                synopsis = text

        film_url = None
        link_el = el.select_one("h1 a, h2 a, .film-title a")
        if link_el and link_el.get("href"):
            href = link_el["href"]
            film_url = href if href.startswith("http") else f"https://paristheaternyc.com{href}"

        showtimes = []
        for st_el in el.select(".showtimes a, a.showtime, .times a, .screening-times a, a[href*='ticket']"):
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
