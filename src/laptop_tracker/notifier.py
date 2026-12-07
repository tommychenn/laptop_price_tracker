"""Notification senders for Discord, Telegram, and Slack webhooks."""

from __future__ import annotations

import logging
import os

import requests

from laptop_tracker.models import PriceAlert

logger = logging.getLogger(__name__)


def format_alert_text(alert: PriceAlert) -> str:
    stock_label = "In Stock" if alert.in_stock is True else ("Out of Stock" if alert.in_stock is False else "Unknown")
    reasons = "\n".join(f"- {r}" for r in alert.reasons)
    return (
        f"[Laptop Deal] {alert.laptop.name} ({alert.laptop.retailer.upper()})\n"
        f"Price: ${alert.current_price:,.2f} (Target: ${alert.laptop.target_price:,.2f}) | Stock: {stock_label}\n"
        f"{reasons}\n"
        f"Link: {alert.laptop.url}"
    )


def send_notifications(alerts: list[PriceAlert], timeout: int = 15) -> int:
    """Send all alerts to any configured notification channels. Returns count of messages sent."""
    if not alerts:
        return 0

    discord_url = os.getenv("DISCORD_WEBHOOK_URL", "").strip()
    slack_url = os.getenv("SLACK_WEBHOOK_URL", "").strip()
    tg_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()

    sent = 0
    if discord_url:
        sent += _send_discord(discord_url, alerts, timeout)
    if slack_url:
        sent += _send_slack(slack_url, alerts, timeout)
    if tg_token and tg_chat_id:
        sent += _send_telegram(tg_token, tg_chat_id, alerts, timeout)

    if not any([discord_url, slack_url, tg_token and tg_chat_id]):
        logger.info("No notification webhooks configured; skipping %d alert(s).", len(alerts))
    return sent


def _send_discord(webhook_url: str, alerts: list[PriceAlert], timeout: int) -> int:
    embeds = []
    for alert in alerts[:10]:
        stock_label = "In Stock" if alert.in_stock is True else ("Out of Stock" if alert.in_stock is False else "Unknown")
        embeds.append(
            {
                "title": f"{alert.laptop.name} ({alert.laptop.retailer.upper()})",
                "url": alert.laptop.url,
                "color": 0x10B981,
                "description": "\n".join(f"• {r}" for r in alert.reasons),
                "fields": [
                    {"name": "Current Price", "value": f"${alert.current_price:,.2f}", "inline": True},
                    {"name": "Target Price", "value": f"${alert.laptop.target_price:,.2f}", "inline": True},
                    {"name": "Availability", "value": stock_label, "inline": True},
                ],
                "footer": {"text": f"Checked at {alert.timestamp}"},
            }
        )
    try:
        resp = requests.post(
            webhook_url,
            json={"content": f"Laptop Price Alert ({len(alerts)} deal(s) found)", "embeds": embeds},
            timeout=timeout,
        )
        resp.raise_for_status()
        return 1
    except requests.RequestException as exc:
        logger.error("Failed to send Discord notification: %s", exc)
        return 0


def _send_slack(webhook_url: str, alerts: list[PriceAlert], timeout: int) -> int:
    text = "\n\n".join(format_alert_text(a) for a in alerts)
    try:
        resp = requests.post(webhook_url, json={"text": text}, timeout=timeout)
        resp.raise_for_status()
        return 1
    except requests.RequestException as exc:
        logger.error("Failed to send Slack notification: %s", exc)
        return 0


def _send_telegram(bot_token: str, chat_id: str, alerts: list[PriceAlert], timeout: int) -> int:
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    text = "\n\n".join(format_alert_text(a) for a in alerts)
    try:
        resp = requests.post(
            url,
            json={"chat_id": chat_id, "text": text, "disable_web_page_preview": True},
            timeout=timeout,
        )
        resp.raise_for_status()
        return 1
    except requests.RequestException as exc:
        logger.error("Failed to send Telegram notification: %s", exc)
        return 0
