from pathlib import Path

import pytest

from quantitative_trading.lana.data import normalize_symbol, read_snapshots_csv, snapshots_from_rows


def test_snapshots_from_rows_normalizes_symbols() -> None:
    snapshots = snapshots_from_rows(
        [
            {
                "symbol": "highusdt",
                "social_mentions": "850",
                "social_rank": "8",
                "price_change_pct": "8.5",
                "volatility_pct": "7.2",
                "open_interest_change_pct": "22",
                "open_interest_usdt": "7275000",
                "last_price": "0.2833",
            }
        ]
    )

    assert snapshots[0].symbol == "HIGH/USDT"
    assert snapshots[0].social_mentions == 850
    assert snapshots[0].last_price == 0.2833


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("BTCUSDT", "BTC/USDT"),
        ("btc_usdt", "BTC/USDT"),
        ("BTC/USDT", "BTC/USDT"),
        ("BTC/USDT:USDT", "BTC/USDT:USDT"),
        (" high/usdt:usdt ", "HIGH/USDT:USDT"),
    ],
)
def test_normalize_symbol_preserves_futures_settlement_suffix(raw: str, expected: str) -> None:
    assert normalize_symbol(raw) == expected


def test_read_snapshots_csv_reports_missing_columns(tmp_path: Path) -> None:
    csv_path = tmp_path / "bad.csv"
    csv_path.write_text("symbol,price_change_pct\nHIGH/USDT,8.5\n", encoding="utf-8")

    with pytest.raises(ValueError, match="missing required columns"):
        read_snapshots_csv(csv_path)
