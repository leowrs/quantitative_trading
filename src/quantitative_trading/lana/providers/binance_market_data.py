"""Binance USD-M futures kline and open-interest market data."""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from collections.abc import Callable

import pandas as pd

from quantitative_trading.lana.data import normalize_symbol


class BinanceFuturesMarketDataClient:
    """Small public-data client for Binance USD-M futures."""

    def __init__(
        self,
        *,
        base_url: str = "https://fapi.binance.com",
        fetch_json: Callable[[str], list] | None = None,
        sleep_seconds: float = 0.15,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._fetch_json = fetch_json or _default_fetch_json
        self._sleep_seconds = sleep_seconds

    def fetch_klines(
        self,
        symbol: str,
        *,
        interval: str,
        start_ms: int,
        end_ms: int,
        limit: int = 1500,
    ) -> list[list[object]]:
        query = urllib.parse.urlencode(
            {
                "symbol": to_binance_symbol(symbol),
                "interval": interval,
                "startTime": start_ms,
                "endTime": end_ms,
                "limit": limit,
            }
        )
        return self._fetch_json(f"{self._base_url}/fapi/v1/klines?{query}")

    def fetch_open_interest_history(
        self,
        symbol: str,
        *,
        period: str,
        start_ms: int,
        end_ms: int,
        limit: int = 500,
    ) -> list[dict[str, str]]:
        query = urllib.parse.urlencode(
            {
                "symbol": to_binance_symbol(symbol),
                "period": period,
                "startTime": start_ms,
                "endTime": end_ms,
                "limit": limit,
            }
        )
        return self._fetch_json(f"{self._base_url}/futures/data/openInterestHist?{query}")

    def throttle(self) -> None:
        if self._sleep_seconds > 0:
            time.sleep(self._sleep_seconds)


def fetch_market_frame(
    symbol: str,
    *,
    interval: str,
    start_ms: int,
    end_ms: int,
    client: BinanceFuturesMarketDataClient | None = None,
) -> pd.DataFrame:
    """Fetch and merge klines with open-interest value history."""

    active_client = client or BinanceFuturesMarketDataClient()
    klines = active_client.fetch_klines(
        symbol,
        interval=interval,
        start_ms=start_ms,
        end_ms=end_ms,
    )
    active_client.throttle()
    oi_rows = active_client.fetch_open_interest_history(
        symbol,
        period=interval,
        start_ms=start_ms,
        end_ms=end_ms,
    )
    kline_frame = parse_klines(symbol, klines)
    oi_frame = parse_open_interest_history(oi_rows)
    merged = kline_frame.join(oi_frame, how="left")
    merged["open_interest_value"] = merged["open_interest_value"].ffill().bfill()
    merged["open_interest"] = merged["open_interest"].ffill().bfill()
    return merged.dropna(subset=["open_interest_value"])


def parse_klines(symbol: str, payload: list[list[object]]) -> pd.DataFrame:
    columns = [
        "open_time",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "close_time",
        "quote_volume",
        "trade_count",
        "taker_buy_base_volume",
        "taker_buy_quote_volume",
        "ignore",
    ]
    frame = pd.DataFrame(payload, columns=columns)
    if frame.empty:
        return _empty_market_frame()
    frame.index = pd.to_datetime(frame["open_time"], unit="ms", utc=True)
    numeric_columns = ["open", "high", "low", "close", "volume", "quote_volume"]
    for column in numeric_columns:
        frame[column] = pd.to_numeric(frame[column], errors="raise")
    frame["symbol"] = normalize_symbol(symbol)
    return frame[["symbol", "open", "high", "low", "close", "volume", "quote_volume"]]


def parse_open_interest_history(payload: list[dict[str, str]]) -> pd.DataFrame:
    frame = pd.DataFrame(payload)
    if frame.empty:
        return pd.DataFrame(columns=["open_interest", "open_interest_value"])
    required = {"sumOpenInterest", "sumOpenInterestValue", "timestamp"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"open-interest payload missing columns: {', '.join(sorted(missing))}")
    timestamps = pd.to_numeric(frame["timestamp"], errors="raise")
    frame.index = pd.to_datetime(timestamps, unit="ms", utc=True)
    frame["open_interest"] = pd.to_numeric(frame["sumOpenInterest"], errors="raise")
    frame["open_interest_value"] = pd.to_numeric(frame["sumOpenInterestValue"], errors="raise")
    frame = frame.sort_index()
    return frame[["open_interest", "open_interest_value"]]


def to_binance_symbol(symbol: str) -> str:
    pair = normalize_symbol(symbol).split(":", maxsplit=1)[0]
    return pair.replace("/", "")


def _default_fetch_json(url: str) -> list:
    request = urllib.request.Request(url, headers={"User-Agent": "quantitative-trading/0.1"})
    with urllib.request.urlopen(request, timeout=20) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if not isinstance(payload, list):
        raise ValueError("expected Binance market-data response to be a list")
    return payload


def _empty_market_frame() -> pd.DataFrame:
    return pd.DataFrame(
        columns=[
            "symbol",
            "open",
            "high",
            "low",
            "close",
            "volume",
            "quote_volume",
        ]
    )
