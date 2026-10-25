#!/usr/bin/env python3
"""Notify Discord with a custom message when the latest daily close is at/above or at/below a given price."""

import argparse
import json
import os
import sqlite3
import urllib.error
import urllib.request


DB_PATH = "/data/db/fx_utils.db"
DISCORD_WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL")
DEFAULT_PAIR = "USD/JPY"


def load_latest_close(db_path: str, pair: str) -> tuple[str, float] | None:
    """Return (date, close) of the latest daily bar for the pair, or None if absent."""
    if not os.path.exists(db_path):
        return None
    with sqlite3.connect(db_path) as conn:
        return conn.execute(
            "SELECT date, close FROM price_history WHERE pair = ? ORDER BY date DESC LIMIT 1",
            (pair,),
        ).fetchone()


def notify_discord(webhook_url: str | None, message: str) -> None:
    if not webhook_url:
        return
    body = json.dumps({"content": message}).encode("utf-8")
    req = urllib.request.Request(
        webhook_url,
        data=body,
        headers={"Content-Type": "application/json", "User-Agent": "fx-utils-bot/1.0"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            resp.read()
    except urllib.error.URLError as e:
        print(f"Warning: Failed to send Discord notification: {e}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pair", nargs="?", default=DEFAULT_PAIR, help="e.g. USD/JPY (default: %(default)s)")
    parser.add_argument("--above", type=float, help="Notify when the latest close is >= this price")
    parser.add_argument("--below", type=float, help="Notify when the latest close is <= this price")
    parser.add_argument("--message", required=True, help="Message to post to Discord when triggered")
    args = parser.parse_args()

    if args.above is None and args.below is None:
        parser.error("at least one of --above or --below is required")

    latest = load_latest_close(DB_PATH, args.pair)
    if latest is None:
        print(f"Warning: No data for {args.pair}")
        return

    date, close = latest
    print(f"{args.pair} {date} close={close}")

    triggered = (args.above is not None and close >= args.above) or (
        args.below is not None and close <= args.below
    )
    if not triggered:
        print("Condition not met, skipping Discord notification")
        return

    message = f"{args.message}\n{args.pair} {date}: close {close}"
    print(message)
    notify_discord(DISCORD_WEBHOOK_URL, message)


if __name__ == "__main__":
    main()
