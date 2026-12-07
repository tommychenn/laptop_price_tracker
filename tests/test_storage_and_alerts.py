"""Unit tests for CSV/JSON storage, alert evaluation, and HTML dashboard generation."""

from __future__ import annotations

import json
from pathlib import Path

from laptop_tracker.models import PriceRecord, TrackedLaptop
from laptop_tracker.report import generate_html_report
from laptop_tracker.storage import (
    append_history,
    compute_item_stats,
    evaluate_alerts,
    load_config,
    load_history,
    save_latest_snapshot,
)


from laptop_tracker.scrapers import SCRAPER_REGISTRY


def test_load_default_config():
    settings, laptops = load_config(Path("config/laptops.yaml"))
    assert settings.currency == "USD"
    assert len(laptops) >= 5
    retailers = {item.retailer for item in laptops}
    assert retailers.issubset(set(SCRAPER_REGISTRY))


def test_storage_alerts_and_report(tmp_path: Path):
    laptop = TrackedLaptop(
        id="g14-bestbuy",
        name="ASUS ROG Zephyrus G14",
        retailer="bestbuy",
        url="https://www.bestbuy.com/site/example/6570270.p",
        target_price=1200.00,
        specs="Ryzen 9 / RTX 4060",
    )
    csv_path = tmp_path / "price_history.csv"
    json_path = tmp_path / "latest_prices.json"
    html_path = tmp_path / "index.html"

    first_record = PriceRecord(
        timestamp="2026-12-01T00:00:00+00:00",
        id=laptop.id,
        name=laptop.name,
        retailer=laptop.retailer,
        price=1400.00,
        target_price=laptop.target_price,
        in_stock=True,
        currency="USD",
        url=laptop.url,
        specs=laptop.specs,
    )
    append_history(csv_path, [first_record])
    prior_history = load_history(csv_path)
    prior_stats = compute_item_stats(prior_history)

    second_record = PriceRecord(
        timestamp="2026-12-02T00:00:00+00:00",
        id=laptop.id,
        name=laptop.name,
        retailer=laptop.retailer,
        price=1199.00,
        target_price=laptop.target_price,
        in_stock=True,
        currency="USD",
        url=laptop.url,
        specs=laptop.specs,
    )

    alerts = evaluate_alerts([laptop], [second_record], prior_stats, min_drop_percent=5.0)
    assert len(alerts) == 1
    assert alerts[0].current_price == 1199.00
    assert len(alerts[0].reasons) == 3  # target reached + >5% drop + new all-time low

    append_history(csv_path, [second_record])
    full_history = load_history(csv_path)
    snapshot = save_latest_snapshot(json_path, [laptop], [second_record], full_history, second_record.timestamp)

    assert json_path.exists()
    loaded = json.loads(json_path.read_text(encoding="utf-8"))
    assert loaded["items"][0]["hit_target"] is True
    assert loaded["items"][0]["min_price"] == 1199.00
    assert loaded["items"][0]["change_amount"] == -201.00

    generate_html_report(snapshot, html_path)
    html_text = html_path.read_text(encoding="utf-8")
    assert "ASUS ROG Zephyrus G14" in html_text
    assert "US Laptop Price Tracker" in html_text
