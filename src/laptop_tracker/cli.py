"""Command-line entrypoint for US Laptop Price Tracker."""

from __future__ import annotations

import argparse
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

from laptop_tracker.models import PriceRecord
from laptop_tracker.notifier import send_notifications
from laptop_tracker.report import generate_html_report
from laptop_tracker.scrapers import get_scraper
from laptop_tracker.storage import (
    append_history,
    compute_item_stats,
    evaluate_alerts,
    load_config,
    load_history,
    save_latest_snapshot,
)

logger = logging.getLogger("laptop_tracker")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Track US laptop prices across major retailers.")
    parser.add_argument("--config", type=Path, default=Path("config/laptops.yaml"), help="Path to watchlist YAML")
    parser.add_argument("--data-dir", type=Path, default=Path("data"), help="Directory for CSV/JSON price data")
    parser.add_argument("--report-path", type=Path, default=Path("docs/index.html"), help="Output HTML dashboard path")
    parser.add_argument("--dry-run", action="store_true", help="Scrape and print results without writing files or notifying")
    parser.add_argument("--no-notify", action="store_true", help="Skip sending webhook/bot notifications")
    parser.add_argument("--report-only", action="store_true", help="Rebuild HTML dashboard from existing data without scraping")
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging")
    return parser


def run(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    settings, laptops = load_config(args.config)
    csv_path = args.data_dir / "price_history.csv"
    json_path = args.data_dir / "latest_prices.json"
    now_iso = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

    existing_history = load_history(csv_path)

    if args.report_only:
        snapshot = save_latest_snapshot(json_path, laptops, [], existing_history, now_iso)
        generate_html_report(snapshot, args.report_path)
        logger.info("Regenerated dashboard at %s", args.report_path)
        return 0

    prior_stats = compute_item_stats(existing_history)
    scrapers_cache = {}
    records: list[PriceRecord] = []

    for idx, laptop in enumerate(laptops):
        if idx > 0 and settings.delay_between_requests_seconds > 0:
            time.sleep(settings.delay_between_requests_seconds)

        scraper = scrapers_cache.get(laptop.retailer)
        if scraper is None:
            scraper = get_scraper(laptop.retailer, settings)
            scrapers_cache[laptop.retailer] = scraper

        logger.info("Checking [%s] %s ...", laptop.retailer, laptop.name)
        result = scraper.scrape(laptop)
        record = PriceRecord(
            timestamp=now_iso,
            id=laptop.id,
            name=laptop.name,
            retailer=laptop.retailer,
            price=result.price,
            target_price=laptop.target_price,
            in_stock=result.in_stock,
            currency=result.currency or settings.currency,
            url=laptop.url,
            specs=laptop.specs,
            source=result.source,
            error=result.error,
        )
        records.append(record)

        if result.ok:
            logger.info("  -> $%.2f (target: $%.2f, in_stock=%s, via=%s)", result.price, laptop.target_price, result.in_stock, result.source)
        else:
            logger.warning("  -> Failed: %s", result.error)

    alerts = evaluate_alerts(laptops, records, prior_stats, settings.min_drop_percent)
    if alerts:
        logger.info("Triggered %d price alert(s)!", len(alerts))
        for alert in alerts:
            logger.info("  ALERT: %s -> $%.2f (%s)", alert.laptop.name, alert.current_price, "; ".join(alert.reasons))

    if args.dry_run:
        logger.info("Dry-run mode enabled; skipping file writes and notifications.")
        return 0

    append_history(csv_path, records)
    updated_history = load_history(csv_path)
    snapshot = save_latest_snapshot(json_path, laptops, records, updated_history, now_iso)
    generate_html_report(snapshot, args.report_path)
    logger.info("Saved history to %s, snapshot to %s, dashboard to %s", csv_path, json_path, args.report_path)

    if not args.no_notify:
        send_notifications(alerts)

    return 0


def main() -> None:
    raise SystemExit(run())


if __name__ == "__main__":
    main()
