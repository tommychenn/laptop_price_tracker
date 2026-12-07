"""B&H Photo Video scraper."""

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


class BHPhotoScraper(BaseScraper):
    retailer = "bhphoto"

    def parse_html(self, html: str, laptop: TrackedLaptop) -> ScrapeResult:
        soup = BeautifulSoup(html, "html.parser")

        price, in_stock, title = extract_json_ld_offers(soup)
        if price is None:
            selectors = [
                "[data-selenium='pricingPrice']",
                "[data-selenium='price']",
                ".price_1",
            ]
            for sel in selectors:
                node = soup.select_one(sel)
                if node:
                    price = parse_price(node.get_text(" ", strip=True))
                    if price is not None:
                        break

        if price is None:
            price = extract_meta_price(soup)

        if in_stock is None:
            stock_node = soup.select_one("[data-selenium='stockStatus'], [data-selenium='addToCartButton']")
            if stock_node:
                in_stock = parse_availability(stock_node.get_text(" ", strip=True))

        if title is None:
            h1 = soup.select_one("[data-selenium='productTitle'], h1")
            if h1:
                title = h1.get_text(" ", strip=True)

        return ScrapeResult(
            price=price,
            in_stock=in_stock,
            title=title,
            source="html",
            error=None if price is not None else "Could not find B&H price in HTML",
        )
