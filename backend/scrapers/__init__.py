from .film_forum import FilmForumScraper
from .ifc_center import IFCCenterScraper
from .anthology import AnthologyScraper
from .quad_cinema import QuadCinemaScraper
from .paris_theater import ParisTheaterScraper
from .metrograph import MetrographScraper
from .angelika import AngelikaScraper

ALL_SCRAPERS = [
    FilmForumScraper,
    IFCCenterScraper,
    AnthologyScraper,
    QuadCinemaScraper,
    ParisTheaterScraper,
    MetrographScraper,
    AngelikaScraper,
]
