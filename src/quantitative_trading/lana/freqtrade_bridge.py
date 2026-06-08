"""Helpers for handing screened pairs to Freqtrade without owning execution."""

from __future__ import annotations

from collections.abc import Iterable

from quantitative_trading.lana.models import Signal


def build_pair_whitelist(signals: Iterable[Signal], trading_mode: str = "futures") -> list[str]:
    """Build a Freqtrade pair whitelist from screened signals."""

    return [_format_pair(signal.symbol, trading_mode=trading_mode) for signal in signals]


def build_config_patch(
    pair_whitelist: list[str],
    *,
    stake_currency: str = "USDT",
    trading_mode: str = "futures",
) -> dict[str, object]:
    """Return a conservative Freqtrade config patch.

    The patch deliberately keeps dry_run enabled. The user can merge it into a full
    Freqtrade config and then backtest or dry-run before any live deployment.
    """

    patch: dict[str, object] = {
        "dry_run": True,
        "risk_plan_execution": "manual_review_required",
        "stake_currency": stake_currency,
        "stake_amount": "unlimited",
        "max_open_trades": min(len(pair_whitelist), 5),
        "exchange": {
            "name": "binance",
            "pair_whitelist": pair_whitelist,
            "pair_blacklist": [],
        },
        "pairlists": [{"method": "StaticPairList"}],
    }
    if trading_mode == "futures":
        patch["trading_mode"] = "futures"
        patch["margin_mode"] = "isolated"
    return patch


def _format_pair(symbol: str, trading_mode: str) -> str:
    normalized = symbol.strip().upper()
    if trading_mode == "futures" and ":" not in normalized:
        return f"{normalized}:USDT"
    return normalized
