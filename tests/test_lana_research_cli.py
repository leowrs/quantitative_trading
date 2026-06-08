import json

import pandas as pd

from quantitative_trading.lana import research_cli


def test_research_cli_returns_optimization_report(monkeypatch, capsys) -> None:
    frame = _market_frame_for_cli()

    def fake_fetch_market_frame(symbol: str, *, interval: str, start_ms: int, end_ms: int):
        return frame

    monkeypatch.setattr(research_cli, "fetch_market_frame", fake_fetch_market_frame)

    exit_code = research_cli.main(
        [
            "optimize",
            "--symbol",
            "SYNTH/USDT:USDT",
            "--days",
            "1",
            "--min-bars",
            "10",
            "--top",
            "1",
            "--max-combinations",
            "2",
            "--min-train-return-pct",
            "-999",
        ]
    )

    assert exit_code == 0
    report = json.loads(capsys.readouterr().out)
    assert report["symbol"] == "SYNTH/USDT:USDT"
    assert report["ranking_metric"].startswith("test.return_pct")
    assert len(report["top"]) == 1


def _market_frame_for_cli():
    length = 80
    index = pd.date_range("2026-01-01", periods=length, freq="15min", tz="UTC")
    close = [100 + i * 1.5 for i in range(length)]
    return pd.DataFrame(
        {
            "symbol": "SYNTH/USDT",
            "open": close,
            "high": [price * 1.03 for price in close],
            "low": [price * 0.99 for price in close],
            "close": close,
            "volume": [1000 + i * 25 for i in range(length)],
            "quote_volume": [100_000 + i * 5_000 for i in range(length)],
            "open_interest_value": [1_000_000 + i * 20_000 for i in range(length)],
        },
        index=index,
    )
