#!/usr/bin/env python3
"""Notify Discord how many daily bars back the latest daily close is above/below the highs/lows of."""

import argparse
import json
import os
import sqlite3
import urllib.error
import urllib.request


DB_PATH = "/data/db/fx_utils.db"
DISCORD_WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL")
HISTORY_OUTPUT_PATH = "/data/output/close_breakout_history.tsv"
DEFAULT_PAIR = "USD/JPY"
DEFAULT_MIN_BARS = 1
DEFAULT_NOTIFY_MIN_BARS = 5


def load_bars(db_path: str, pair: str) -> list[tuple[str, float, float, float]]:
    """Return (date, close, high, low) rows for the pair, oldest first."""
    if not os.path.exists(db_path):
        return []
    with sqlite3.connect(db_path) as conn:
        return conn.execute(
            "SELECT date, close, high, low FROM price_history WHERE pair = ? ORDER BY date",
            (pair,),
        ).fetchall()


def count_break_bars(bars: list[tuple[str, float, float, float]]) -> tuple[int, int]:
    """For the last bar, return (high_bars, low_bars).

    high_bars: largest N such that the close is above the highs of the previous N bars.
    low_bars: largest N such that the close is below the lows of the previous N bars.
    """
    last_close = bars[-1][1]
    previous = bars[:-1]

    high_bars = 0
    for _, _, h, _ in reversed(previous):
        if last_close <= h:
            break
        high_bars += 1

    low_bars = 0
    for _, _, _, l in reversed(previous):
        if last_close >= l:
            break
        low_bars += 1

    return high_bars, low_bars


def run_history(pairs: list[str], min_bars: int) -> None:
    """Write the break counts for every date of every pair to HISTORY_OUTPUT_PATH."""
    os.makedirs(os.path.dirname(HISTORY_OUTPUT_PATH), exist_ok=True)
    written = 0
    with open(HISTORY_OUTPUT_PATH, "w") as f:
        f.write("pair\tdate\tclose\thigh_bars\tlow_bars\n")
        for pair in pairs:
            bars = load_bars(DB_PATH, pair)
            if len(bars) < 2:
                print(f"Warning: Not enough data for {pair}, skipping")
                continue
            for i in range(1, len(bars)):
                high_bars, low_bars = count_break_bars(bars[: i + 1])
                if max(high_bars, low_bars) < min_bars:
                    continue
                date, close, _, _ = bars[i]
                f.write(f"{pair}\t{date}\t{close}\t{high_bars}\t{low_bars}\n")
                written += 1

    print(f"Wrote {written} rows to {HISTORY_OUTPUT_PATH}")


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
    parser.add_argument("pairs", nargs="*", default=[DEFAULT_PAIR], help="e.g. USD/JPY EUR/USD")
    parser.add_argument(
        "--min-bars",
        type=int,
        default=DEFAULT_MIN_BARS,
        help="Only report breaks spanning at least this many bars (default: %(default)s)",
    )
    parser.add_argument(
        "--notify-min-bars",
        type=int,
        default=DEFAULT_NOTIFY_MIN_BARS,
        help="Only post to Discord breaks spanning at least this many bars (default: %(default)s)",
    )
    parser.add_argument(
        "--history",
        action="store_true",
        help=(
            "skip the latest-bar check and write the break counts for every date "
            f"to {HISTORY_OUTPUT_PATH} (no Discord notification)"
        ),
    )
    args = parser.parse_args()

    if args.history:
        run_history(args.pairs, args.min_bars)
        return

    lines: list[str] = []
    notify_lines: list[str] = []
    for pair in args.pairs:
        bars = load_bars(DB_PATH, pair)
        if len(bars) < 2:
            print(f"Warning: Not enough data for {pair}, skipping")
            continue

        date, close, _, _ = bars[-1]
        high_bars, low_bars = count_break_bars(bars)
        print(f"{pair} {date} close={close}: high_bars={high_bars} low_bars={low_bars}")

        if high_bars >= args.min_bars:
            line = f"{pair} {date}: close {close} is above the highs of the last {high_bars} daily bars"
            lines.append(line)
            if high_bars >= args.notify_min_bars:
                notify_lines.append(line)
        if low_bars >= args.min_bars:
            line = f"{pair} {date}: close {close} is below the lows of the last {low_bars} daily bars"
            lines.append(line)
            if low_bars >= args.notify_min_bars:
                notify_lines.append(line)

    if not lines:
        print("No breaks to report")
        return

    print("\n".join(lines))
    if not notify_lines:
        print(f"No breaks reach --notify-min-bars={args.notify_min_bars}, skipping Discord notification")
        return
    notify_discord(DISCORD_WEBHOOK_URL, "\n".join(notify_lines))


if __name__ == "__main__":
    main()
