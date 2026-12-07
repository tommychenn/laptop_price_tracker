"""Micro Center US scraper."""

from __future__ import annotations

from bs4 import BeautifulSoup

from laptop_tracker.models import ScrapeResult, TrackedLaptop
from laptop_tracker.scrapers.base import (
    BaseScraper,
    extract_json_ld_offers,
    extract_meta_price,
    parse_availability,
    parse_price,
)


class MicroCenterScraper(BaseScraper):
    retailer = "microcenter"

    def parse_html(self, html: str, laptop: TrackedLaptop) -> ScrapeResult:
        soup = BeautifulSoup(html, "html.parser")

        price, in_stock, title = extract_json_ld_offers(soup)
        if price is None:
            pricing = soup.select_one("#pricing, span[data-price], [itemprop='price']")
            if pricing:
                price = parse_price(
                    pricing.get("data-price")
                    or pricing.get("content")
                    or pricing.get_text(" ", strip=True)
                )

        if price is None:
            price = extract_meta_price(soup)

        if in_stock is None:
            inv = soup.select_one(".inventoryCnt, #pnlInventory, .stock")
            if inv:
                in_stock = parse_availability(inv.get_text(" ", strip=True))

        if title is None:
            h1 = soup.select_one("h1 span[data-name], h1")
            if h1:
                title = h1.get("data-name") or h1.get_text(" ", strip=True)

        return ScrapeResult(
            price=price,
            in_stock=in_stock,
            title=title,
            source="html",
            error=None if price is not None else "Could not find Micro Center price in HTML",
        )
