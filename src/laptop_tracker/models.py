"""Data models for US Laptop Price Tracker."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(slots=True)
class TrackerSettings:
    currency: str = "USD"
    request_timeout_seconds: int = 20
    delay_between_requests_seconds: float = 1.5
    min_drop_percent: float = 5.0
    user_agent: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    )


@dataclass(slots=True)
class TrackedLaptop:
    id: str
    name: str
    retailer: str
    url: str
    target_price: float
    specs: str = ""
    category: str = ""
    cp_note: str = ""
    sku: str | None = None
    enabled: bool = True


@dataclass(slots=True)
class ScrapeResult:
    price: float | None
    in_stock: bool | None
    currency: str = "USD"
    title: str | None = None
    source: str = "html"
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.price is not None and self.error is None


@dataclass(slots=True)
class PriceRecord:
    timestamp: str
    id: str
    name: str
    retailer: str
    price: float | None
    target_price: float
    in_stock: bool | None
    currency: str
    url: str
    specs: str = ""
    source: str = "html"
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class PriceAlert:
    laptop: TrackedLaptop
    current_price: float
    previous_price: float | None
    all_time_low: float | None
    reasons: list[str]
    in_stock: bool | None
    timestamp: str
