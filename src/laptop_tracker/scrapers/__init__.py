"""Retailer scraper registry."""

from __future__ import annotations

from laptop_tracker.models import TrackerSettings
from laptop_tracker.scrapers.amazon import AmazonScraper
from laptop_tracker.scrapers.base import BaseScraper
from laptop_tracker.scrapers.bestbuy import BestBuyScraper
from laptop_tracker.scrapers.bhphoto import BHPhotoScraper
from laptop_tracker.scrapers.microcenter import MicroCenterScraper
from laptop_tracker.scrapers.newegg import NeweggScraper

SCRAPER_REGISTRY: dict[str, type[BaseScraper]] = {
    "bestbuy": BestBuyScraper,
    "amazon": AmazonScraper,
    "bhphoto": BHPhotoScraper,
    "newegg": NeweggScraper,
    "microcenter": MicroCenterScraper,
}


def get_scraper(retailer: str, settings: TrackerSettings) -> BaseScraper:
    key = retailer.strip().lower()
    cls = SCRAPER_REGISTRY.get(key)
    if cls is None:
        supported = ", ".join(sorted(SCRAPER_REGISTRY))
        raise ValueError(f"Unsupported retailer '{retailer}'. Supported: {supported}")
    return cls(settings=settings)
