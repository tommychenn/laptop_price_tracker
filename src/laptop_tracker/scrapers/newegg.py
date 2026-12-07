"""Newegg US scraper."""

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


class NeweggScraper(BaseScraper):
    retailer = "newegg"

    def parse_html(self, html: str, laptop: TrackedLaptop) -> ScrapeResult:
        soup = BeautifulSoup(html, "html.parser")

        price, in_stock, title = extract_json_ld_offers(soup)
        if price is None:
            price_current = soup.select_one(".price-current")
            if price_current:
                strong = price_current.select_one("strong")
                sup = price_current.select_one("sup")
                if strong:
                    raw = strong.get_text(strip=True) + (sup.get_text(strip=True) if sup else "")
                    price = parse_price(raw)
                else:
                    price = parse_price(price_current.get_text(" ", strip=True))

        if price is None:
            price = extract_meta_price(soup)

        if in_stock is None:
            inv = soup.select_one(".product-inventory, #ProductBuy .btn-primary")
            if inv:
                in_stock = parse_availability(inv.get_text(" ", strip=True))

        if title is None:
            h1 = soup.select_one("h1.product-title, h1")
            if h1:
                title = h1.get_text(" ", strip=True)

        return ScrapeResult(
            price=price,
            in_stock=in_stock,
            title=title,
            source="html",
            error=None if price is not None else "Could not find Newegg price in HTML",
        )
