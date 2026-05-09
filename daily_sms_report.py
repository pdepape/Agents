#!/usr/bin/env python3
"""Generate the top trade ideas and send them through Twilio SMS."""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

from market_agent import TickerAnalysis, generate_analyses, ranked_analyses


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate top trade ideas and send them by SMS."
    )
    parser.add_argument("--tickers", nargs="+", required=True, help="Tickers to analyze")
    parser.add_argument("--benchmark", default="SPY", help="Benchmark ticker, default: SPY")
    parser.add_argument(
        "--lookback",
        choices=["day", "week"],
        default="day",
        help="Compare the last trading day or week",
    )
    parser.add_argument(
        "--csv-dir",
        type=Path,
        help="Directory containing CSV files for each ticker",
    )
    parser.add_argument(
        "--use-yfinance",
        action="store_true",
        help="Download prices via yfinance",
    )
    parser.add_argument(
        "--history-bars",
        type=int,
        default=30,
        help="How many recent bars to load",
    )
    parser.add_argument(
        "--top-n",
        type=int,
        default=3,
        help="How many trade ideas to include in the text",
    )
    parser.add_argument(
        "--save-report",
        type=Path,
        help="Optional path to save the generated SMS body",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the SMS body without sending it",
    )
    return parser.parse_args()


def required_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def trade_label(analysis: TickerAnalysis) -> str:
    if analysis.suggestion == "bullish":
        return "BUY"
    if analysis.suggestion == "neutral":
        return "WATCH"
    return "AVOID"


def build_sms_body(
    analyses: list[TickerAnalysis],
    benchmark: str,
    benchmark_return: float,
    lookback: str,
    top_n: int,
) -> str:
    ordered = ranked_analyses(analyses)[:top_n]
    timestamp = datetime.now().strftime("%Y-%m-%d")
    lines = [
        f"Top {len(ordered)} trades for {timestamp}",
        f"Window: {lookback} | {benchmark}: {benchmark_return:+.2f}%",
    ]
    for index, item in enumerate(ordered, start=1):
        lines.append(
            f"{index}. {item.ticker} {trade_label(item)} "
            f"score {item.score:.1f} "
            f"ret {item.period_return:+.2f}% "
            f"rel {item.relative_strength:+.2f}%"
        )
    lines.append("Research only, not personalized financial advice.")
    return "\n".join(lines)


def send_sms(message_body: str) -> None:
    account_sid = required_env("TWILIO_ACCOUNT_SID")
    auth_token = required_env("TWILIO_AUTH_TOKEN")
    from_number = required_env("TWILIO_FROM_NUMBER")
    to_number = required_env("TO_PHONE_NUMBER")

    endpoint = (
        f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"
    )
    payload = urllib.parse.urlencode(
        {"From": from_number, "To": to_number, "Body": message_body}
    ).encode("utf-8")
    request = urllib.request.Request(endpoint, data=payload, method="POST")
    auth_bytes = f"{account_sid}:{auth_token}".encode("utf-8")
    auth_header = base64.b64encode(auth_bytes).decode("ascii")
    request.add_header("Authorization", f"Basic {auth_header}")
    request.add_header("Content-Type", "application/x-www-form-urlencoded")

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        details = exc.read().decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"Twilio SMS failed: {exc.code} {details}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Unable to reach Twilio: {exc.reason}") from exc

    parsed = json.loads(body)
    if parsed.get("error_message"):
        raise RuntimeError(f"Twilio SMS failed: {parsed['error_message']}")


def main() -> int:
    args = parse_args()
    if not args.use_yfinance and args.csv_dir is None:
        print("error: provide --csv-dir or use --use-yfinance", file=sys.stderr)
        return 2

    try:
        analyses, benchmark_return = generate_analyses(
            tickers=args.tickers,
            benchmark=args.benchmark,
            lookback=args.lookback,
            csv_dir=args.csv_dir,
            use_yfinance=args.use_yfinance,
            history_bars=args.history_bars,
        )
        message_body = build_sms_body(
            analyses=analyses,
            benchmark=args.benchmark,
            benchmark_return=benchmark_return,
            lookback=args.lookback,
            top_n=max(1, args.top_n),
        )

        if args.save_report is not None:
            args.save_report.parent.mkdir(parents=True, exist_ok=True)
            args.save_report.write_text(message_body + "\n", encoding="utf-8")

        if args.dry_run:
            print(message_body)
            return 0

        send_sms(message_body)
        print(f"SMS sent to {os.environ.get('TO_PHONE_NUMBER', '').strip()}")
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
