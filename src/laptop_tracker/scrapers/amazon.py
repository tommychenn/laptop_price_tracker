"""Amazon US scraper."""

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


class AmazonScraper(BaseScraper):
    retailer = "amazon"

    def parse_html(self, html: str, laptop: TrackedLaptop) -> ScrapeResult:
        soup = BeautifulSoup(html, "html.parser")

        price: float | None = None
        selectors = [
            "#corePriceDisplay_desktop_feature_div span.a-price span.a-offscreen",
            "#corePrice_feature_div span.a-price span.a-offscreen",
            "span.priceToPay span.a-offscreen",
            "#priceblock_ourprice",
            "#priceblock_dealprice",
            "span.a-price span.a-offscreen",
        ]
        for sel in selectors:
            node = soup.select_one(sel)
            if node:
                price = parse_price(node.get_text(" ", strip=True))
                if price is not None:
                    break

        if price is None:
            whole = soup.select_one("span.a-price-whole")
            frac = soup.select_one("span.a-price-fraction")
            if whole:
                raw = whole.get_text(strip=True).rstrip(".")
                if frac:
                    raw = f"{raw}.{frac.get_text(strip=True)}"
                price = parse_price(raw)

        in_stock: bool | None = None
        title: str | None = None
        if price is None:
            price, in_stock, title = extract_json_ld_offers(soup)
        if price is None:
            price = extract_meta_price(soup)

        avail_node = soup.select_one("#availability span, #outOfStock")
        if avail_node:
            parsed = parse_availability(avail_node.get_text(" ", strip=True))
            if parsed is not None:
                in_stock = parsed

        title_node = soup.select_one("#productTitle")
        if title_node:
            title = title_node.get_text(" ", strip=True)
        elif title is None and soup.title:
            title = soup.title.get_text(strip=True)

        return ScrapeResult(
            price=price,
            in_stock=in_stock,
            title=title,
            source="html",
            error=None if price is not None else "Could not find Amazon US price in HTML",
        )
