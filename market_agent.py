#!/usr/bin/env python3
"""Simple market-checking agent for day/week investment ideas.

This script is intentionally small and transparent. It produces educational
signals from recent price data and does not attempt to provide personalized
financial advice.
"""

from __future__ import annotations

import argparse
import csv
import statistics
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple


TRADING_BARS = {"day": 1, "week": 5}


@dataclass
class PriceBar:
    date: str
    close: float


@dataclass
class TickerAnalysis:
    ticker: str
    latest_close: float
    period_return: float
    relative_strength: float
    short_ma: float
    long_ma: float
    volatility: float
    score: float
    suggestion: str
    rationale: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Check the market over the last day or week and generate simple suggestions."
    )
    parser.add_argument("--tickers", nargs="+", required=True, help="Tickers to analyze")
    parser.add_argument("--benchmark", default="SPY", help="Benchmark ticker, default: SPY")
    parser.add_argument(
        "--lookback",
        choices=sorted(TRADING_BARS.keys()),
        default="day",
        help="Compare performance over the last trading day or week",
    )
    parser.add_argument(
        "--csv-dir",
        type=Path,
        help="Directory containing one CSV per ticker, for example data/AAPL.csv",
    )
    parser.add_argument(
        "--use-yfinance",
        action="store_true",
        help="Download data from Yahoo Finance using yfinance",
    )
    parser.add_argument(
        "--history-bars",
        type=int,
        default=30,
        help="How many recent bars to load when available",
    )
    return parser.parse_args()


def load_prices_from_csv(csv_path: Path) -> List[PriceBar]:
    if not csv_path.exists():
        raise FileNotFoundError(f"Missing CSV for ticker: {csv_path}")

    bars: List[PriceBar] = []
    with csv_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError(f"CSV has no header: {csv_path}")

        for row in reader:
            date = row.get("Date") or row.get("date")
            close_text = (
                row.get("Adj Close")
                or row.get("adj_close")
                or row.get("Close")
                or row.get("close")
            )
            if not date or not close_text:
                continue
            bars.append(PriceBar(date=date, close=float(close_text)))

    bars.sort(key=lambda bar: bar.date)
    return bars


def load_prices_with_yfinance(ticker: str, history_bars: int) -> List[PriceBar]:
    try:
        import yfinance as yf
    except ImportError as exc:
        raise RuntimeError(
            "yfinance is not installed. Run `pip install yfinance` or use --csv-dir."
        ) from exc

    history = yf.Ticker(ticker).history(period="3mo", auto_adjust=True)
    if history.empty:
        raise RuntimeError(f"No price history returned for {ticker}")

    bars: List[PriceBar] = []
    for index, row in history.tail(history_bars).iterrows():
        bars.append(PriceBar(date=index.strftime("%Y-%m-%d"), close=float(row["Close"])))
    return bars


def load_ticker_history(
    ticker: str,
    csv_dir: Optional[Path],
    use_yfinance: bool,
    history_bars: int,
) -> List[PriceBar]:
    if use_yfinance:
        return load_prices_with_yfinance(ticker, history_bars)

    if csv_dir is None:
        raise RuntimeError("Provide --csv-dir or enable --use-yfinance.")

    return load_prices_from_csv(csv_dir / f"{ticker}.csv")


def pct_change(new_value: float, old_value: float) -> float:
    if old_value == 0:
        return 0.0
    return ((new_value - old_value) / old_value) * 100.0


def recent_returns(closes: List[float]) -> List[float]:
    return [pct_change(current, previous) for previous, current in zip(closes, closes[1:])]


def analyze_ticker(
    ticker: str,
    bars: List[PriceBar],
    benchmark_return: float,
    lookback: str,
) -> TickerAnalysis:
    required_bars = TRADING_BARS[lookback]
    if len(bars) <= required_bars:
        raise ValueError(
            f"{ticker} does not have enough history for lookback={lookback}. Need more than {required_bars} bars."
        )

    closes = [bar.close for bar in bars]
    latest_close = closes[-1]
    period_return = pct_change(closes[-1], closes[-1 - required_bars])
    relative_strength = period_return - benchmark_return

    short_window = min(5, len(closes))
    long_window = min(20, len(closes))
    short_ma = statistics.mean(closes[-short_window:])
    long_ma = statistics.mean(closes[-long_window:])

    returns = recent_returns(closes[-10:]) if len(closes) >= 3 else [0.0]
    volatility = statistics.pstdev(returns) if len(returns) > 1 else 0.0

    trend_bonus = 1.5 if short_ma > long_ma else -1.5
    momentum_score = period_return * 0.5
    strength_score = relative_strength * 0.7
    volatility_penalty = volatility * 0.25
    score = momentum_score + strength_score + trend_bonus - volatility_penalty

    if score >= 3:
        suggestion = "bullish"
    elif score >= 0:
        suggestion = "neutral"
    else:
        suggestion = "avoid"

    rationale_parts = [
        f"return {period_return:.2f}%",
        f"vs benchmark {relative_strength:+.2f}%",
        "trend up" if short_ma > long_ma else "trend soft",
        f"volatility {volatility:.2f}",
    ]

    return TickerAnalysis(
        ticker=ticker,
        latest_close=latest_close,
        period_return=period_return,
        relative_strength=relative_strength,
        short_ma=short_ma,
        long_ma=long_ma,
        volatility=volatility,
        score=score,
        suggestion=suggestion,
        rationale=", ".join(rationale_parts),
    )


def generate_analyses(
    tickers: Sequence[str],
    benchmark: str,
    lookback: str,
    csv_dir: Optional[Path],
    use_yfinance: bool,
    history_bars: int,
) -> Tuple[List[TickerAnalysis], float]:
    benchmark_bars = load_ticker_history(
        benchmark,
        csv_dir=csv_dir,
        use_yfinance=use_yfinance,
        history_bars=history_bars,
    )
    benchmark_return = pct_change(
        benchmark_bars[-1].close, benchmark_bars[-1 - TRADING_BARS[lookback]].close
    )

    analyses: List[TickerAnalysis] = []
    for ticker in tickers:
        bars = load_ticker_history(
            ticker,
            csv_dir=csv_dir,
            use_yfinance=use_yfinance,
            history_bars=history_bars,
        )
        analyses.append(
            analyze_ticker(
                ticker=ticker,
                bars=bars,
                benchmark_return=benchmark_return,
                lookback=lookback,
            )
        )
    return analyses, benchmark_return


def ranked_analyses(analyses: Sequence[TickerAnalysis]) -> List[TickerAnalysis]:
    return sorted(analyses, key=lambda item: item.score, reverse=True)


def print_report(
    analyses: Iterable[TickerAnalysis],
    benchmark: str,
    benchmark_return: float,
    lookback: str,
) -> None:
    ordered = ranked_analyses(list(analyses))

    print("Market Suggestion Report")
    print("=" * 24)
    print(f"Window: last trading {lookback}")
    print(f"Benchmark: {benchmark} ({benchmark_return:+.2f}%)")
    print()

    for index, item in enumerate(ordered, start=1):
        print(
            f"{index}. {item.ticker}: {item.suggestion.upper()} | "
            f"score {item.score:.2f} | return {item.period_return:+.2f}% | "
            f"relative {item.relative_strength:+.2f}%"
        )
        print(f"   Rationale: {item.rationale}")
        print(f"   Latest close: {item.latest_close:.2f}")
        print()

    top_pick = ordered[0]
    print("Top idea")
    print("-" * 8)
    print(
        f"{top_pick.ticker} ranks highest for the selected window based on relative strength, "
        f"trend, and volatility-adjusted momentum."
    )
    print("Use this as a starting point for deeper research, not as personalized financial advice.")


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
    except Exception as exc:  # pragma: no cover - CLI-friendly error path
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print_report(
        analyses=analyses,
        benchmark=args.benchmark,
        benchmark_return=benchmark_return,
        lookback=args.lookback,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
