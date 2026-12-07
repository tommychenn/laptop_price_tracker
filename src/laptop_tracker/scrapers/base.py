"""Base scraper utilities and shared HTML/JSON-LD parsing helpers."""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from typing import Any

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from laptop_tracker.models import ScrapeResult, TrackedLaptop, TrackerSettings

PRICE_RE = re.compile(r"\$?\s*([0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]{1,2})?|[0-9]+(?:\.[0-9]{1,2})?)")


def parse_price(raw: Any) -> float | None:
    """Extract a positive USD float price from raw text or numeric input."""
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        val = float(raw)
        return round(val, 2) if val > 0 else None
    text = str(raw).strip()
    if not text:
        return None
    match = PRICE_RE.search(text)
    if not match:
        return None
    try:
        val = float(match.group(1).replace(",", ""))
    except ValueError:
        return None
    return round(val, 2) if val > 0 else None


def parse_availability(raw: Any) -> bool | None:
    """Convert schema.org availability URLs or text to a boolean."""
    if raw is None:
        return None
    text = re.sub(r"[_-]+", " ", str(raw).lower())
    if any(k in text for k in ("outofstock", "out of stock", "sold out", "unavailable", "discontinued")):
        return False
    if any(k in text for k in ("instock", "in stock", "available", "add to cart", "limitedavailability")):
        return True
    return None


def extract_json_ld_offers(soup: BeautifulSoup) -> tuple[float | None, bool | None, str | None]:
    """Search JSON-LD script blocks for Product offer price, stock, and name."""
    scripts = soup.find_all("script", attrs={"type": "application/ld+json"})
    for script in scripts:
        raw = script.string or script.get_text()
        if not raw or not raw.strip():
            continue
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            continue

        candidates: list[dict[str, Any]] = []
        if isinstance(payload, dict):
            if "@graph" in payload and isinstance(payload["@graph"], list):
                candidates.extend(x for x in payload["@graph"] if isinstance(x, dict))
            candidates.append(payload)
        elif isinstance(payload, list):
            candidates.extend(x for x in payload if isinstance(x, dict))

        for item in candidates:
            item_type = item.get("@type")
            types = item_type if isinstance(item_type, list) else [item_type]
            if not any(str(t).lower() == "product" for t in types if t):
                continue

            title = item.get("name")
            offers = item.get("offers")
            offer_list = offers if isinstance(offers, list) else ([offers] if isinstance(offers, dict) else [])
            for offer in offer_list:
                if not isinstance(offer, dict):
                    continue
                price = parse_price(offer.get("price") or offer.get("lowPrice"))
                in_stock = parse_availability(offer.get("availability"))
                if price is not None:
                    return price, in_stock, str(title) if title else None
    return None, None, None


def extract_meta_price(soup: BeautifulSoup) -> float | None:
    """Extract price from OpenGraph / schema meta tags."""
    meta_selectors = [
        {"property": "product:price:amount"},
        {"property": "og:price:amount"},
        {"itemprop": "price"},
        {"name": "twitter:data1"},
    ]
    for attrs in meta_selectors:
        tag = soup.find("meta", attrs=attrs)
        if tag and tag.get("content"):
            price = parse_price(tag["content"])
            if price is not None:
                return price
    return None


class BaseScraper(ABC):
    retailer: str = "generic"

    def __init__(self, settings: TrackerSettings, session: requests.Session | None = None) -> None:
        self.settings = settings
        self.session = session or self._build_session()

    def _build_session(self) -> requests.Session:
        session = requests.Session()
        retry = Retry(
            total=2,
            backoff_factor=1.0,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=("GET",),
        )
        adapter = HTTPAdapter(max_retries=retry)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        session.headers.update(
            {
                "User-Agent": self.settings.user_agent,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
            }
        )
        return session

    def fetch_html(self, url: str) -> str:
        resp = self.session.get(url, timeout=self.settings.request_timeout_seconds)
        resp.raise_for_status()
        return resp.text

    def scrape(self, laptop: TrackedLaptop) -> ScrapeResult:
        try:
            html = self.fetch_html(laptop.url)
        except requests.RequestException as exc:
            return ScrapeResult(price=None, in_stock=None, error=f"HTTP error: {exc}")
        return self.parse_html(html, laptop)

    @abstractmethod
    def parse_html(self, html: str, laptop: TrackedLaptop) -> ScrapeResult:
        """Parse product page HTML and return a ScrapeResult."""
