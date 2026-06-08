"""Binance USD-M futures open-interest provider."""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from collections.abc import Callable


class BinanceFuturesOpenInterestClient:
    """Small client for Binance's public open-interest history endpoint."""

    def __init__(
        self,
        *,
        base_url: str = "https://fapi.binance.com",
        fetch_json: Callable[[str], list[dict[str, str]]] | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._fetch_json = fetch_json or _default_fetch_json

    def fetch_change_pct(self, symbol: str, *, period: str = "5m", limit: int = 2) -> float:
        if limit < 2:
            raise ValueError("limit must be at least 2")

        url = self._build_url(symbol=symbol, period=period, limit=limit)
        payload = _sort_open_interest_rows(self._fetch_json(url))
        if len(payload) < 2:
            raise ValueError("open-interest response must contain at least two rows")

        first = float(payload[0]["sumOpenInterestValue"])
        last = float(payload[-1]["sumOpenInterestValue"])
        if first <= 0:
            raise ValueError("first open-interest value must be positive")
        return (last - first) / first * 100

    def _build_url(self, *, symbol: str, period: str, limit: int) -> str:
        query = urllib.parse.urlencode(
            {
                "symbol": _to_binance_symbol(symbol),
                "period": period,
                "limit": limit,
            }
        )
        return f"{self._base_url}/futures/data/openInterestHist?{query}"


def _default_fetch_json(url: str) -> list[dict[str, str]]:
    request = urllib.request.Request(url, headers={"User-Agent": "quantitative-trading/0.1"})
    with urllib.request.urlopen(request, timeout=10) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if not isinstance(payload, list):
        raise ValueError("expected Binance open-interest response to be a list")
    return payload


def _sort_open_interest_rows(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    try:
        return sorted(rows, key=lambda row: int(row["timestamp"]))
    except KeyError as exc:
        raise ValueError("open-interest row missing timestamp") from exc
    except (TypeError, ValueError) as exc:
        raise ValueError("open-interest timestamp must be an integer") from exc


def _to_binance_symbol(symbol: str) -> str:
    pair = symbol.strip().upper().split(":", maxsplit=1)[0]
    return pair.replace("/", "").replace("-", "").replace("_", "")
