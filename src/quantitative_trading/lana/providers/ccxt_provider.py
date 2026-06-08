"""Optional CCXT provider boundary for exchange data.

CCXT is intentionally optional so the core screener remains fast to test. Install
the `market` extra before using this module against live exchange APIs.
"""

from __future__ import annotations

from typing import Any


class CcxtMarketDataClient:
    """Thin wrapper around CCXT exchange instances."""

    def __init__(self, exchange_id: str = "binance", **exchange_kwargs: Any) -> None:
        try:
            import ccxt  # type: ignore[import-not-found]
        except ImportError as exc:
            message = "Install the market extra to use CCXT: pip install -e .[market]"
            raise RuntimeError(message) from exc

        exchange_class = getattr(ccxt, exchange_id)
        self.exchange = exchange_class(exchange_kwargs)

    def fetch_open_interest(self, symbol: str) -> dict[str, Any]:
        """Delegate to CCXT's unified open-interest method when available."""

        if not self.exchange.has.get("fetchOpenInterest"):
            raise RuntimeError(f"{self.exchange.id} does not support fetchOpenInterest")
        result = self.exchange.fetch_open_interest(symbol)
        if not isinstance(result, dict):
            raise ValueError("CCXT fetch_open_interest returned an unexpected payload")
        return result
