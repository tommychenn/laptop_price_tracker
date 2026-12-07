"""Configuration loading, CSV/JSON persistence, and alert evaluation."""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import yaml

from laptop_tracker.models import PriceAlert, PriceRecord, TrackedLaptop, TrackerSettings

CSV_FIELDNAMES = [
    "timestamp",
    "id",
    "name",
    "retailer",
    "price",
    "target_price",
    "in_stock",
    "currency",
    "url",
    "source",
    "error",
]


def load_config(config_path: Path) -> tuple[TrackerSettings, list[TrackedLaptop]]:
    """Load tracker settings and enabled laptops from YAML."""
    data = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    raw_settings = data.get("settings") or {}
    settings = TrackerSettings(
        currency=str(raw_settings.get("currency", "USD")),
        request_timeout_seconds=int(raw_settings.get("request_timeout_seconds", 20)),
        delay_between_requests_seconds=float(raw_settings.get("delay_between_requests_seconds", 1.5)),
        min_drop_percent=float(raw_settings.get("min_drop_percent", 5.0)),
        user_agent=str(raw_settings.get("user_agent", TrackerSettings.user_agent)),
    )

    laptops: list[TrackedLaptop] = []
    for entry in data.get("laptops") or []:
        if not entry.get("enabled", True):
            continue
        laptops.append(
            TrackedLaptop(
                id=str(entry["id"]),
                name=str(entry["name"]),
                retailer=str(entry["retailer"]).strip().lower(),
                url=str(entry["url"]),
                target_price=float(entry["target_price"]),
                specs=str(entry.get("specs", "")),
                category=str(entry.get("category", "")),
                cp_note=str(entry.get("cp_note", "")),
                sku=str(entry["sku"]) if entry.get("sku") is not None else None,
                enabled=bool(entry.get("enabled", True)),
            )
        )
    return settings, laptops


def load_history(csv_path: Path) -> list[dict[str, Any]]:
    """Read existing price history rows from CSV."""
    if not csv_path.exists():
        return []
    rows: list[dict[str, Any]] = []
    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            price_raw = (row.get("price") or "").strip()
            target_raw = (row.get("target_price") or "").strip()
            stock_raw = (row.get("in_stock") or "").strip().lower()
            rows.append(
                {
                    "timestamp": row.get("timestamp", ""),
                    "id": row.get("id", ""),
                    "name": row.get("name", ""),
                    "retailer": row.get("retailer", ""),
                    "price": float(price_raw) if price_raw else None,
                    "target_price": float(target_raw) if target_raw else None,
                    "in_stock": True if stock_raw == "true" else (False if stock_raw == "false" else None),
                    "currency": row.get("currency", "USD"),
                    "url": row.get("url", ""),
                    "source": row.get("source", ""),
                    "error": row.get("error", "") or None,
                }
            )
    return rows


def append_history(csv_path: Path, records: list[PriceRecord]) -> None:
    """Append new PriceRecord rows to CSV, creating headers if needed."""
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    file_exists = csv_path.exists() and csv_path.stat().st_size > 0
    with csv_path.open("a", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDNAMES)
        if not file_exists:
            writer.writeheader()
        for rec in records:
            writer.writerow(
                {
                    "timestamp": rec.timestamp,
                    "id": rec.id,
                    "name": rec.name,
                    "retailer": rec.retailer,
                    "price": f"{rec.price:.2f}" if rec.price is not None else "",
                    "target_price": f"{rec.target_price:.2f}",
                    "in_stock": "" if rec.in_stock is None else ("true" if rec.in_stock else "false"),
                    "currency": rec.currency,
                    "url": rec.url,
                    "source": rec.source,
                    "error": rec.error or "",
                }
            )


def compute_item_stats(history: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Compute per-item historical price stats (previous, min, max, count)."""
    by_id: dict[str, list[float]] = defaultdict(list)
    for row in history:
        if row.get("price") is not None:
            by_id[row["id"]].append(float(row["price"]))

    stats: dict[str, dict[str, Any]] = {}
    for item_id, prices in by_id.items():
        stats[item_id] = {
            "last_price": prices[-1],
            "min_price": min(prices),
            "max_price": max(prices),
            "samples": len(prices),
        }
    return stats


def evaluate_alerts(
    laptops: list[TrackedLaptop],
    records: list[PriceRecord],
    prior_stats: dict[str, dict[str, Any]],
    min_drop_percent: float,
) -> list[PriceAlert]:
    """Determine which scraped records should trigger a price alert."""
    laptop_map = {item.id: item for item in laptops}
    alerts: list[PriceAlert] = []

    for rec in records:
        if rec.price is None or rec.in_stock is False:
            continue
        laptop = laptop_map.get(rec.id)
        if laptop is None:
            continue

        prev_info = prior_stats.get(rec.id, {})
        previous_price = prev_info.get("last_price")
        all_time_low = prev_info.get("min_price")
        reasons: list[str] = []

        if rec.price <= laptop.target_price:
            reasons.append(f"Reached target price (${rec.price:,.2f} <= ${laptop.target_price:,.2f})")

        if previous_price is not None and previous_price > 0 and rec.price < previous_price:
            drop_pct = ((previous_price - rec.price) / previous_price) * 100.0
            if drop_pct >= min_drop_percent:
                reasons.append(
                    f"Dropped {drop_pct:.1f}% from previous price (${previous_price:,.2f} -> ${rec.price:,.2f})"
                )

        if all_time_low is not None and rec.price < all_time_low:
            reasons.append(f"New all-time low (previous low ${all_time_low:,.2f})")

        if reasons:
            alerts.append(
                PriceAlert(
                    laptop=laptop,
                    current_price=rec.price,
                    previous_price=previous_price,
                    all_time_low=min(all_time_low, rec.price) if all_time_low is not None else rec.price,
                    reasons=reasons,
                    in_stock=rec.in_stock,
                    timestamp=rec.timestamp,
                )
            )
    return alerts


def save_latest_snapshot(
    json_path: Path,
    laptops: list[TrackedLaptop],
    records: list[PriceRecord],
    full_history: list[dict[str, Any]],
    updated_at: str,
) -> dict[str, Any]:
    """Write latest_prices.json combining current snapshot and historical stats."""
    json_path.parent.mkdir(parents=True, exist_ok=True)
    record_by_id = {rec.id: rec for rec in records}
    history_by_id: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in full_history:
        if row.get("price") is not None:
            history_by_id[row["id"]].append(
                {"timestamp": row["timestamp"], "price": row["price"]}
            )

    items_payload: list[dict[str, Any]] = []
    for laptop in laptops:
        rec = record_by_id.get(laptop.id)
        points = history_by_id.get(laptop.id, [])
        prices = [p["price"] for p in points]

        current_price = rec.price if rec and rec.price is not None else (prices[-1] if prices else None)
        previous_price = prices[-2] if len(prices) >= 2 else None
        change_amount = round(current_price - previous_price, 2) if (current_price is not None and previous_price is not None) else None
        change_percent = (
            round((change_amount / previous_price) * 100.0, 2)
            if (change_amount is not None and previous_price)
            else None
        )

        items_payload.append(
            {
                "id": laptop.id,
                "name": laptop.name,
                "retailer": laptop.retailer,
                "category": laptop.category,
                "cp_note": laptop.cp_note,
                "url": laptop.url,
                "specs": laptop.specs,
                "target_price": laptop.target_price,
                "current_price": current_price,
                "previous_price": previous_price,
                "min_price": min(prices) if prices else None,
                "max_price": max(prices) if prices else None,
                "change_amount": change_amount,
                "change_percent": change_percent,
                "hit_target": current_price is not None and current_price <= laptop.target_price,
                "in_stock": rec.in_stock if rec else None,
                "source": rec.source if rec else None,
                "error": rec.error if rec else None,
                "last_checked": rec.timestamp if rec else (points[-1]["timestamp"] if points else None),
                "history": points[-90:],
            }
        )

    payload = {
        "updated_at": updated_at,
        "currency": "USD",
        "items": items_payload,
    }
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return payload
