"""CSV data loading for social, price, and OI snapshots."""

from __future__ import annotations

import csv
from collections.abc import Iterable, Mapping
from pathlib import Path

from quantitative_trading.lana.models import MarketSnapshot

REQUIRED_COLUMNS = {
    "symbol",
    "social_mentions",
    "social_rank",
    "price_change_pct",
    "volatility_pct",
    "open_interest_change_pct",
    "open_interest_usdt",
    "last_price",
}


def read_snapshots_csv(path: str | Path) -> list[MarketSnapshot]:
    """Read market snapshots from a CSV file."""

    csv_path = Path(path)
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError("CSV file is empty")
        missing = REQUIRED_COLUMNS.difference(reader.fieldnames)
        if missing:
            raise ValueError(f"CSV missing required columns: {', '.join(sorted(missing))}")
        return snapshots_from_rows(reader)


def snapshots_from_rows(rows: Iterable[Mapping[str, str]]) -> list[MarketSnapshot]:
    """Convert CSV-like mappings into typed market snapshots."""

    return [_snapshot_from_row(row) for row in rows]


def _snapshot_from_row(row: Mapping[str, str]) -> MarketSnapshot:
    return MarketSnapshot(
        symbol=normalize_symbol(row["symbol"]),
        social_mentions=int(float(row["social_mentions"])),
        social_rank=int(float(row["social_rank"])),
        price_change_pct=float(row["price_change_pct"]),
        volatility_pct=float(row["volatility_pct"]),
        open_interest_change_pct=float(row["open_interest_change_pct"]),
        open_interest_usdt=float(row["open_interest_usdt"]),
        volume_usdt=_optional_float(row.get("volume_usdt")),
        last_price=float(row["last_price"]),
    )


def normalize_symbol(symbol: str) -> str:
    """Normalize Binance-style symbols into CCXT/Freqtrade pair format."""

    normalized = symbol.strip().upper().replace("-", "/").replace("_", "/")
    if "/" in normalized:
        if ":" in normalized:
            pair, settle = normalized.split(":", maxsplit=1)
            base, quote = pair.split("/", maxsplit=1)
            return f"{base}/{quote}:{settle}"
        base, quote = normalized.split("/", maxsplit=1)
        return f"{base}/{quote}"

    compact = normalized.replace("/", "")
    quote_assets = ("USDT", "USDC", "BUSD", "BTC", "ETH")
    for quote in quote_assets:
        if compact.endswith(quote) and len(compact) > len(quote):
            return f"{compact[: -len(quote)]}/{quote}"
    return normalized


def _optional_float(value: str | None) -> float | None:
    if value is None or value == "":
        return None
    return float(value)
