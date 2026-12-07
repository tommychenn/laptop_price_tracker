"""Best Buy US scraper (supports official Products API + HTML fallback)."""

from __future__ import annotations

import os
import re

import requests
from bs4 import BeautifulSoup

from laptop_tracker.models import ScrapeResult, TrackedLaptop, TrackerSettings
from laptop_tracker.scrapers.base import (
    BaseScraper,
    extract_json_ld_offers,
    extract_meta_price,
    parse_availability,
    parse_price,
)

SKU_RE = re.compile(r"(?:skuId=|/)(\d{7})(?:\.p|\b)")


class BestBuyScraper(BaseScraper):
    retailer = "bestbuy"

    def __init__(
        self,
        settings: TrackerSettings,
        session: requests.Session | None = None,
        api_key: str | None = None,
    ) -> None:
        super().__init__(settings, session)
        self.api_key = api_key if api_key is not None else os.getenv("BESTBUY_API_KEY")

    def _extract_sku(self, laptop: TrackedLaptop) -> str | None:
        if laptop.sku:
            return str(laptop.sku)
        match = SKU_RE.search(laptop.url)
        return match.group(1) if match else None

    def scrape(self, laptop: TrackedLaptop) -> ScrapeResult:
        sku = self._extract_sku(laptop)
        if self.api_key and sku:
            api_result = self._scrape_via_api(sku)
            if api_result.ok:
                return api_result
        return super().scrape(laptop)

    def _scrape_via_api(self, sku: str) -> ScrapeResult:
        endpoint = f"https://api.bestbuy.com/v1/products/{sku}.json"
        params = {
            "apiKey": self.api_key,
            "show": "sku,name,salePrice,regularPrice,onlineAvailability,inStoreAvailability",
        }
        try:
            resp = self.session.get(endpoint, params=params, timeout=self.settings.request_timeout_seconds)
            resp.raise_for_status()
            data = resp.json()
        except (requests.RequestException, ValueError) as exc:
            return ScrapeResult(price=None, in_stock=None, source="bestbuy_api", error=f"API error: {exc}")

        price = parse_price(data.get("salePrice") or data.get("regularPrice"))
        in_stock = bool(data.get("onlineAvailability") or data.get("inStoreAvailability"))
        return ScrapeResult(
            price=price,
            in_stock=in_stock,
            title=data.get("name"),
            source="bestbuy_api",
            error=None if price is not None else "Price missing in Best Buy API response",
        )

    def parse_html(self, html: str, laptop: TrackedLaptop) -> ScrapeResult:
        soup = BeautifulSoup(html, "html.parser")

        price, in_stock, title = extract_json_ld_offers(soup)
        if price is None:
            selectors = [
                "[data-testid='customer-price'] span",
                ".priceView-hero-price span[aria-hidden='true']",
                ".priceView-customer-price span",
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
            add_btn = soup.select_one("button.add-to-cart-button, [data-button-state]")
            if add_btn:
                state = add_btn.get("data-button-state") or add_btn.get_text(" ", strip=True)
                in_stock = parse_availability(state)

        if title is None and soup.title:
            title = soup.title.get_text(strip=True)

        return ScrapeResult(
            price=price,
            in_stock=in_stock,
            title=title,
            source="html",
            error=None if price is not None else "Could not find Best Buy price in HTML",
        )
